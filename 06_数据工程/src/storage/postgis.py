"""PostGIS 入库：DDL 应用、增量 upsert、半径查询封装。

职责边界
--------
* A4 只建 **数据层自有表**（``pois`` / ``poi_attributes`` / 人口 / 租金 / 交通 / 竞品）。
* ``locations`` / ``location_scores`` 属业务表，由 Backend 用 Flyway 建表，
  A4 仅在 ``docs/data-dictionary.md`` 与 ``schemas/*.json`` 中提供字段契约。
* 所有写入均以「自然键 upsert」实现，**重复执行结果一致**（幂等）。

坐标口径：全部为 WGS84；``geom`` 为数据库侧生成列，写入时无需传值。
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence

from src.sources.base import read_fixture_csv

__all__ = ["PostgisLoader", "PostgisError"]


class PostgisError(RuntimeError):
    """PostGIS 入库异常。"""


def _import_driver():  # type: ignore[no-untyped-def]
    """按可用性导入 PostgreSQL 驱动。

    Returns:
        psycopg2 或 psycopg 模块。

    Raises:
        PostgisError: 未安装任何驱动。
    """
    try:
        import psycopg2  # type: ignore

        return psycopg2
    except ImportError:
        pass
    try:
        import psycopg  # type: ignore

        return psycopg
    except ImportError as exc:
        raise PostgisError(
            "未安装 PostgreSQL 驱动，请执行: pip install psycopg2-binary（或 psycopg[binary]）"
        ) from exc


class PostgisLoader:
    """PostGIS 数据入库器。"""

    def __init__(self, dsn: str, schema: str = "public") -> None:
        """初始化入库器。

        Args:
            dsn: PostgreSQL 连接串。
            schema: 目标 schema 名。
        """
        self.dsn = dsn
        self.schema = schema
        self._connection: Any = None

    # ------------------------------------------------------------------
    # 连接管理
    # ------------------------------------------------------------------
    def connect(self) -> Any:
        """建立数据库连接。

        Returns:
            数据库连接对象。

        Raises:
            PostgisError: 连接失败。
        """
        if self._connection is not None:
            return self._connection
        driver = _import_driver()
        try:
            self._connection = driver.connect(self.dsn)
        except Exception as exc:  # noqa: BLE001 - 统一转换为数据层异常
            raise PostgisError(f"数据库连接失败: {exc}") from exc
        return self._connection

    def close(self) -> None:
        """关闭数据库连接。"""
        if self._connection is not None:
            try:
                self._connection.close()
            finally:
                self._connection = None

    def __enter__(self) -> "PostgisLoader":
        self.connect()
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.close()

    @contextmanager
    def cursor(self) -> Iterator[Any]:
        """获取游标上下文（自动提交 / 回滚）。"""
        connection = self.connect()
        cursor = connection.cursor()
        try:
            yield cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # DDL
    # ------------------------------------------------------------------
    def apply_ddl(self, ddl_dir: Optional[Path] = None) -> List[str]:
        """按顺序执行 DDL 脚本（幂等，可重复执行）。

        Args:
            ddl_dir: DDL 目录，默认 ``06_数据工程/db/ddl``。

        Returns:
            已执行的脚本文件名列表。
        """
        from src.config import DDL_DIR

        directory = Path(ddl_dir) if ddl_dir else DDL_DIR
        scripts = sorted(directory.glob("*.sql"))
        if not scripts:
            raise PostgisError(f"未找到 DDL 脚本: {directory}")
        executed: List[str] = []
        with self.cursor() as cursor:
            for script in scripts:
                cursor.execute(script.read_text(encoding="utf-8"))
                executed.append(script.name)
        return executed

    # ------------------------------------------------------------------
    # 入库
    # ------------------------------------------------------------------
    def load_fixtures(self, fixture_dir: Optional[Path] = None) -> Dict[str, int]:
        """将合成数据（fixture）写入 PostGIS。

        Args:
            fixture_dir: fixture 目录，默认 ``06_数据工程/data/fixtures``。

        Returns:
            各表受影响行数统计。

        Raises:
            PostgisError: fixture 缺失或写入失败。
        """
        from src.config import FIXTURE_DIR

        directory = Path(fixture_dir) if fixture_dir else FIXTURE_DIR
        pois = read_fixture_csv(directory / "pois.csv")
        population = read_fixture_csv(directory / "population_density.csv")
        rents = read_fixture_csv(directory / "rent_samples.csv")
        transport = read_fixture_csv(directory / "transport_stations.csv")
        competitors = read_fixture_csv(directory / "competitors.csv")

        stats: Dict[str, int] = {}
        with self.cursor() as cursor:
            stats["pois"] = self._upsert_pois(cursor, pois)
            stats["population_density"] = self._upsert_simple(
                cursor,
                table="population_density",
                key_column="district_code",
                rows=population,
                columns=[
                    "district_code",
                    "district_name",
                    "longitude",
                    "latitude",
                    "population_density",
                    "population_total",
                    "age_0_14_pct",
                    "age_15_64_pct",
                    "age_65_plus_pct",
                    "avg_annual_income_yuan",
                    "consumer_power_index",
                    "data_year",
                    "source",
                    "data_source",
                ],
            )
            stats["rent_samples"] = self._upsert_simple(
                cursor,
                table="rent_samples",
                key_column="rent_key",
                rows=rents,
                columns=[
                    "rent_key",
                    "area_name",
                    "longitude",
                    "latitude",
                    "rent_per_sqm",
                    "property_type",
                    "floor_level",
                    "area_sqm",
                    "data_month",
                    "source",
                    "data_source",
                ],
            )
            stats["transport_stations"] = self._upsert_simple(
                cursor,
                table="transport_stations",
                key_column="station_key",
                rows=transport,
                columns=[
                    "station_key",
                    "station_name",
                    "station_type",
                    "line_name",
                    "longitude",
                    "latitude",
                    "daily_passenger_flow",
                    "exit_count",
                    "service_hours",
                    "source",
                    "data_source",
                ],
            )
            stats["competitors"] = self._upsert_simple(
                cursor,
                table="competitors",
                key_column="competitor_key",
                rows=competitors,
                columns=[
                    "competitor_key",
                    "brand_name",
                    "brand_type",
                    "store_name",
                    "category",
                    "longitude",
                    "latitude",
                    "rating",
                    "review_count",
                    "estimated_daily_traffic",
                    "avg_order_value_yuan",
                    "business_area_sqm",
                    "source",
                    "data_source",
                ],
            )
            # 批量写入后刷新统计信息，保证空间索引被查询计划器正确选中
            for table in (
                "pois",
                "poi_attributes",
                "population_density",
                "rent_samples",
                "transport_stations",
                "competitors",
            ):
                cursor.execute(f"ANALYZE {table}")
        return stats

    def _upsert_pois(self, cursor: Any, rows: Sequence[Dict[str, Any]]) -> int:
        """按源系统自然键 upsert POI（含扩展属性表）。

        对 **内容未变化** 的记录不执行 UPDATE：``pois.geom`` 是 STORED 生成列，
        每次 UPDATE 都会重写该列并使 GiST 空间索引膨胀（膨胀后查询计划器会
        弃用空间索引改走普通索引，半径圈查询性能显著下降）。跳过无变化行
        既保持幂等语义，也避免表与空间索引的物理膨胀。

        Args:
            cursor: 数据库游标。
            rows: POI 记录。

        Returns:
            受影响行数。
        """
        if not rows:
            return 0
        keys = [row["poi_key"] for row in rows]
        cursor.execute(
            "SELECT pa.source_poi_id, pa.poi_id FROM poi_attributes pa "
            "WHERE pa.source_poi_id = ANY(%s)",
            (keys,),
        )
        mapping = {source_key: poi_id for source_key, poi_id in cursor.fetchall()}

        affected = 0
        for row in rows:
            source_key = row["poi_key"]
            payload = (
                row["name"],
                row["category"],
                float(row["longitude"]),
                float(row["latitude"]),
                row.get("address") or None,
                row.get("source") or "FIXTURE",
            )
            if source_key in mapping:
                poi_id = mapping[source_key]
                # 仅当业务字段确实发生变化时才 UPDATE，避免重写 STORED 生成列 geom
                cursor.execute(
                    """
                    UPDATE pois
                       SET name = %s, category = %s, longitude = %s, latitude = %s,
                           address = %s, source = %s
                     WHERE id = %s
                       AND (name, category, longitude, latitude, address, source)
                           IS DISTINCT FROM (%s, %s, %s, %s, %s, %s)
                    """,
                    payload + (poi_id,) + payload,
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO pois (name, category, longitude, latitude, address, source)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    payload,
                )
                poi_id = cursor.fetchone()[0]
                mapping[source_key] = poi_id
            extra = json.dumps(
                {
                    "sub_category": row.get("sub_category") or "",
                    "origin_hint": row.get("origin_hint") or "",
                    "data_source": row.get("data_source") or "FIXTURE",
                },
                ensure_ascii=False,
            )
            cursor.execute(
                """
                INSERT INTO poi_attributes
                    (poi_id, source_poi_id, rating, review_count, business_area_sqm,
                     tel, open_hours, extra)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (poi_id) DO UPDATE SET
                    source_poi_id = EXCLUDED.source_poi_id,
                    rating = EXCLUDED.rating,
                    review_count = EXCLUDED.review_count,
                    business_area_sqm = EXCLUDED.business_area_sqm,
                    tel = EXCLUDED.tel,
                    open_hours = EXCLUDED.open_hours,
                    extra = EXCLUDED.extra,
                    updated_at = now()
                WHERE (poi_attributes.source_poi_id, poi_attributes.rating,
                       poi_attributes.review_count, poi_attributes.business_area_sqm,
                       poi_attributes.tel, poi_attributes.open_hours, poi_attributes.extra)
                      IS DISTINCT FROM
                      (EXCLUDED.source_poi_id, EXCLUDED.rating,
                       EXCLUDED.review_count, EXCLUDED.business_area_sqm,
                       EXCLUDED.tel, EXCLUDED.open_hours, EXCLUDED.extra)
                """,
                (
                    poi_id,
                    source_key,
                    _to_float(row.get("rating")),
                    _to_int(row.get("review_count")),
                    _to_float(row.get("business_area_sqm")),
                    row.get("tel") or None,
                    row.get("open_hours") or None,
                    extra,
                ),
            )
            affected += 1
        return affected

    def _upsert_simple(
        self,
        cursor: Any,
        table: str,
        key_column: str,
        rows: Sequence[Dict[str, Any]],
        columns: Sequence[str],
    ) -> int:
        """按唯一键通用 upsert。

        与 :meth:`_upsert_pois` 同理：内容未变化的行不执行 UPDATE，避免
        重复导入造成的表膨胀与索引退化。

        Args:
            cursor: 数据库游标。
            table: 目标表。
            key_column: 唯一键列。
            rows: 记录列表。
            columns: 写入列（顺序对应 rows 的值）。

        Returns:
            受影响行数。
        """
        if not rows:
            return 0
        placeholders = ", ".join(["%s"] * len(columns))
        column_sql = ", ".join(columns)
        update_sql = ", ".join(f"{col} = EXCLUDED.{col}" for col in columns if col != key_column)
        # 值未变化的行不执行 UPDATE：避免重复导入时无谓地重写行与索引
        comparable = [col for col in columns if col != key_column]
        where_sql = ""
        if comparable:
            current = ", ".join(f"{table}.{col}" for col in comparable)
            incoming = ", ".join(f"EXCLUDED.{col}" for col in comparable)
            where_sql = f" WHERE ({current}) IS DISTINCT FROM ({incoming})"
        conflict_sql = (
            f"ON CONFLICT ({key_column}) DO UPDATE SET {update_sql}, updated_at = now(){where_sql}"
        )
        values = [tuple(_coerce(row.get(col)) for col in columns) for row in rows]
        cursor.executemany(
            f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders}) {conflict_sql}",
            values,
        )
        return len(values)

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def count_rows(self) -> Dict[str, int]:
        """统计各表行数。

        Returns:
            表名 -> 行数。
        """
        tables = [
            "pois",
            "poi_attributes",
            "population_density",
            "rent_samples",
            "transport_stations",
            "competitors",
        ]
        stats: Dict[str, int] = {}
        with self.cursor() as cursor:
            for table in tables:
                cursor.execute(f"SELECT count(*) FROM {table}")
                stats[table] = int(cursor.fetchone()[0])
        return stats

    def pois_within_radius(
        self,
        longitude: float,
        latitude: float,
        radius_m: float,
        category: Optional[str] = None,
        limit: int = 1000,
    ) -> List[Dict[str, Any]]:
        """调用数据库半径查询函数。

        Args:
            longitude: 中心经度（WGS84）。
            latitude: 中心纬度（WGS84）。
            radius_m: 半径（米）。
            category: 业态过滤，可为空。
            limit: 返回条数上限。

        Returns:
            POI 记录列表（含 distance_m）。
        """
        with self.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM pois_within_radius(%s, %s, %s, %s, %s)",
                (longitude, latitude, radius_m, category, limit),
            )
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def category_stats_within_radius(
        self,
        longitude: float,
        latitude: float,
        radius_m: float,
    ) -> List[Dict[str, Any]]:
        """调用业态统计函数（AI 特征）。

        Args:
            longitude: 中心经度。
            latitude: 中心纬度。
            radius_m: 半径（米）。

        Returns:
            各业态 POI 数量列表。
        """
        with self.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM poi_category_stats_within_radius(%s, %s, %s)",
                (longitude, latitude, radius_m),
            )
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _to_float(value: Any) -> Optional[float]:
    """空串转 ``None``，其余转 float。"""
    if value is None or value == "":
        return None
    return float(value)


def _to_int(value: Any) -> Optional[int]:
    """空串转 ``None``，其余转 int。"""
    if value is None or value == "":
        return None
    return int(float(value))


def _coerce(value: Any) -> Any:
    """空串统一转 ``None``（写入 numeric / integer 列时避免类型错误）。"""
    if value == "":
        return None
    return value
