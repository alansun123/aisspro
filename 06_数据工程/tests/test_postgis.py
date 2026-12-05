"""PostGIS 集成测试（真实数据库，必须真实执行）。

连接信息来源（见 ``tests/conftest.py``）：

* ``POSTGIS_TEST_DSN``；或
* ``POSTGRES_HOST`` / ``POSTGRES_PORT`` / ``POSTGRES_DB`` / ``POSTGRES_USER`` /
  ``POSTGRES_PASSWORD``（与 CI job env 同名）。

本模块全部用例带 ``integration`` marker：

```bash
# 本地（脚本会起一次性 PostGIS + Redis 容器）
./scripts/run_integration_tests.sh

# 显式指定连接
POSTGIS_TEST_DSN="postgresql://aisspro:pw@localhost:5432/aisspro_test" \
  python -m pytest tests -v --tb=short -m integration
```

严格模式：显式以 ``-m integration`` 运行时，未配置数据库属于配置错误，
用例直接失败而非 skip —— 集成步骤不允许「零执行通过」。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.sources.base import read_fixture_csv  # noqa: E402
from src.storage.postgis import PostgisLoader  # noqa: E402

pytestmark = pytest.mark.integration

#: 上海市中心（WGS84），合成数据的参考中心点
CENTER_LON = 121.4737
CENTER_LAT = 31.2304


@pytest.fixture(scope="module")
def loader(postgis_dsn: str):
    """已连接的 PostGIS 入库器（模块级复用）。"""
    instance = PostgisLoader(dsn=postgis_dsn)
    instance.connect()
    yield instance
    instance.close()


@pytest.fixture(scope="module")
def loaded(loader: PostgisLoader, fixture_dir: Path) -> Dict[str, int]:
    """执行 DDL 并导入合成数据。"""
    loader.apply_ddl(PROJECT_ROOT / "db" / "ddl")
    return loader.load_fixtures(fixture_dir)


def test_postgis_extension_available(loader: PostgisLoader) -> None:
    """目标库必须真的装了 PostGIS（而非普通 PostgreSQL）。"""
    with loader.cursor() as cursor:
        cursor.execute("SELECT postgis_version()")
        row = cursor.fetchone()
    assert row is not None
    assert row[0]


def test_ddl_is_idempotent(loader: PostgisLoader) -> None:
    """DDL 重复执行不报错（Flyway 迁移前置条件）。"""
    executed = loader.apply_ddl(PROJECT_ROOT / "db" / "ddl")
    assert len(executed) >= 5


def test_fixtures_loaded(loaded: Dict[str, int]) -> None:
    """合成数据应完整入库。"""
    assert loaded["pois"] == 1500
    assert loaded["population_density"] == 8
    assert loaded["rent_samples"] == 420
    assert loaded["transport_stations"] == 160
    assert loaded["competitors"] == 320


def test_load_is_idempotent(
    loader: PostgisLoader, fixture_dir: Path, loaded: Dict[str, int]
) -> None:
    """重复导入不应产生重复行（增量幂等）。"""
    counts_before = loader.count_rows()
    loader.load_fixtures(fixture_dir)
    counts_after = loader.count_rows()
    assert counts_before == counts_after


def test_stored_coordinates_are_wgs84(loader: PostgisLoader, fixture_dir: Path, loaded) -> None:
    """入库坐标必须与 fixture 中的 WGS84 原值一致（纠偏只在适配层发生）。"""
    expected = {
        row["poi_key"]: (float(row["longitude"]), float(row["latitude"]))
        for row in read_fixture_csv(fixture_dir / "pois.csv")
    }
    assert len(expected) == 1500
    with loader.cursor() as cursor:
        cursor.execute("""
            SELECT pa.source_poi_id, p.longitude, p.latitude,
                   ST_X(p.geom::geometry) AS geom_lon, ST_Y(p.geom::geometry) AS geom_lat
              FROM pois p
              JOIN poi_attributes pa ON pa.poi_id = p.id
            """)
        rows = cursor.fetchall()
    assert len(rows) == 1500
    for source_poi_id, lon, lat, geom_lon, geom_lat in rows:
        want_lon, want_lat = expected[source_poi_id]
        assert lon == pytest.approx(want_lon, abs=1e-9)
        assert lat == pytest.approx(want_lat, abs=1e-9)
        # 生成列必须由经纬度派生，不得出现第二套坐标
        assert geom_lon == pytest.approx(lon, abs=1e-9)
        assert geom_lat == pytest.approx(lat, abs=1e-9)


def test_radius_functions_return_expected_ranges(loader: PostgisLoader) -> None:
    """500m / 1km / 3km 半径圈查询结果应单调不减。"""
    counts = [len(loader.pois_within_radius(CENTER_LON, CENTER_LAT, r)) for r in (500, 1000, 3000)]
    assert counts[0] <= counts[1] <= counts[2]
    assert counts[0] > 0


def test_radius_query_filters_by_category(loader: PostgisLoader) -> None:
    """业态过滤应生效。"""
    rows = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 3000, category="餐饮")
    assert rows
    assert all(row["category"] == "餐饮" for row in rows)


def test_radius_query_returns_data_source_flag(loader: PostgisLoader) -> None:
    """结果必须带 data_source（FIXTURE / LIVE）真实性标识。"""
    rows = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)
    assert rows
    assert all(row["data_source"] in ("LIVE", "FIXTURE") for row in rows)
    assert all(row["data_source"] == "FIXTURE" for row in rows)


def test_distance_meters_are_consistent(loader: PostgisLoader) -> None:
    """distance_m 应落在半径范围内且单位为米。"""
    rows = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)
    assert rows
    assert all(0 <= row["distance_m"] <= 500 for row in rows)


def test_radius_query_is_deterministic(loader: PostgisLoader) -> None:
    """同一查询重复执行结果完全一致（可复现性）。"""
    first = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000)
    second = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000)
    assert first == second


def test_category_stats_function(loader: PostgisLoader) -> None:
    """业态统计函数应返回各业态数量。"""
    stats = loader.category_stats_within_radius(CENTER_LON, CENTER_LAT, 1000)
    assert stats
    assert sum(item["poi_count"] for item in stats) > 0


def test_category_stats_match_radius_query(loader: PostgisLoader) -> None:
    """业态统计与逐业态半径查询的条数必须一致（同一口径）。"""
    stats = loader.category_stats_within_radius(CENTER_LON, CENTER_LAT, 1000)
    for item in stats:
        rows = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000, category=item["category"])
        assert len(rows) == item["poi_count"]


def test_geography_column_is_generated(loader: PostgisLoader) -> None:
    """geom 应为自动派生的生成列（写入时无需传值）。"""
    with loader.cursor() as cursor:
        cursor.execute(
            "SELECT is_generated FROM information_schema.columns "
            "WHERE table_name = 'pois' AND column_name = 'geom'"
        )
        row = cursor.fetchone()
    assert row is not None
    assert row[0] == "ALWAYS"


def test_gist_index_exists(loader: PostgisLoader) -> None:
    """空间索引应存在。"""
    with loader.cursor() as cursor:
        cursor.execute(
            "SELECT indexname FROM pg_indexes WHERE tablename = 'pois' AND indexname = 'idx_pois_geom'"
        )
        assert cursor.fetchone() is not None


def test_radius_query_uses_spatial_index(loader: PostgisLoader) -> None:
    """半径查询应能走 GiST 空间索引（而非全表扫描）。

    小数据集下查询计划器可能合理地选择顺序扫描，因此此处关闭顺序扫描与位图扫描，
    以验证 **索引可用性**：该查询形态必须能命中 ``idx_pois_geom``。
    """
    with loader.cursor() as cursor:
        cursor.execute("SET LOCAL enable_seqscan = off")
        cursor.execute("SET LOCAL enable_bitmapscan = off")
        cursor.execute(
            "EXPLAIN (COSTS OFF) SELECT * FROM pois_within_3km(%s, %s)", (CENTER_LON, CENTER_LAT)
        )
        plan = "\n".join(row[0] for row in cursor.fetchall())
    assert "idx_pois_geom" in plan
    assert "st_dwithin" in plan.lower()


def test_statistics_refreshed_after_load(loader: PostgisLoader) -> None:
    """批量写入后应刷新统计信息，避免查询计划器因陈旧统计而放弃索引。"""
    with loader.cursor() as cursor:
        cursor.execute("SELECT reltuples FROM pg_class WHERE relname = 'pois'")
        row = cursor.fetchone()
    assert row is not None
    assert row[0] is not None and row[0] > 0


def test_repeated_load_does_not_bloat_table(loader: PostgisLoader, fixture_dir: Path) -> None:
    """重复导入不得导致表与空间索引物理膨胀。

    ``pois.geom`` 是 STORED 生成列，若 upsert 对内容未变的行也执行 UPDATE，
    每次导入都会重写该列并使 GiST 索引持续膨胀；膨胀到一定程度后，
    查询计划器会放弃空间索引改走普通索引，半径圈查询性能显著下降。
    """
    with loader.cursor() as cursor:
        cursor.execute(
            "SELECT relname, relpages FROM pg_class " "WHERE relname IN ('pois', 'idx_pois_geom')"
        )
        before = {row[0]: int(row[1]) for row in cursor.fetchall()}

    # 连续导入两次（内容完全相同，理论上不产生任何行变更）
    loader.load_fixtures(fixture_dir)
    loader.load_fixtures(fixture_dir)

    with loader.cursor() as cursor:
        cursor.execute(
            "SELECT relname, relpages FROM pg_class " "WHERE relname IN ('pois', 'idx_pois_geom')"
        )
        after = {row[0]: int(row[1]) for row in cursor.fetchall()}

    assert set(before) == set(after) == {"pois", "idx_pois_geom"}
    for name in ("pois", "idx_pois_geom"):
        # 允许极小的统计波动，但不允许出现数量级膨胀
        assert after[name] <= before[name] * 1.2, (
            f"{name} 物理页数从 {before[name]} 膨胀到 {after[name]}，"
            "说明重复导入重写了未变更的行"
        )


def test_spatial_index_still_chosen_after_repeated_load(
    loader: PostgisLoader, fixture_dir: Path
) -> None:
    """多轮导入后，半径查询仍须命中 GiST 空间索引（索引未被弃用）。"""
    loader.load_fixtures(fixture_dir)
    loader.load_fixtures(fixture_dir)
    with loader.cursor() as cursor:
        cursor.execute("SET LOCAL enable_seqscan = off")
        cursor.execute("SET LOCAL enable_bitmapscan = off")
        cursor.execute(
            "EXPLAIN (COSTS OFF) SELECT * FROM pois_within_3km(%s, %s)", (CENTER_LON, CENTER_LAT)
        )
        plan = "\n".join(row[0] for row in cursor.fetchall())
    assert "idx_pois_geom" in plan, "查询计划器已弃用 GiST 空间索引，半径查询将退化为大范围扫描"


def test_soft_deleted_pois_are_excluded(loader: PostgisLoader, loaded: Dict[str, int]) -> None:
    """逻辑删除的数据一律不出现在半径查询结果中（放最后执行，且自清理）。"""
    inserted_id = None
    try:
        with loader.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO pois (name, category, longitude, latitude, address, source, is_deleted)
                VALUES ('集成测试软删除样本', '餐饮', %s, %s, NULL, 'FIXTURE', true)
                RETURNING id
                """,
                (CENTER_LON, CENTER_LAT),
            )
            inserted_id = cursor.fetchone()[0]

        ids: List[int] = [
            row["id"] for row in loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)
        ]
        assert inserted_id not in ids

        with loader.cursor() as cursor:
            cursor.execute("UPDATE pois SET is_deleted = false WHERE id = %s", (inserted_id,))
        ids_after: List[int] = [
            row["id"] for row in loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)
        ]
        assert inserted_id in ids_after
    finally:
        if inserted_id is not None:
            with loader.cursor() as cursor:
                cursor.execute("DELETE FROM pois WHERE id = %s", (inserted_id,))
