"""PostGIS 集成测试。

需要可用的 PostgreSQL 15 + PostGIS 实例，通过环境变量指定连接串：

```bash
export POSTGIS_TEST_DSN="postgresql://postgres:dev_only_change_me@localhost:55432/aisspro"
pytest tests/test_postgis.py -q
```

未设置 `POSTGIS_TEST_DSN` 时全部跳过，保证无数据库环境下测试仍可运行。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.storage.postgis import PostgisLoader  # noqa: E402

DSN = os.getenv("POSTGIS_TEST_DSN", "")

pytestmark = pytest.mark.skipif(not DSN, reason="未设置 POSTGIS_TEST_DSN，跳过 PostGIS 集成测试")


@pytest.fixture(scope="module")
def loader() -> PostgisLoader:
    """PostGIS 入库器。"""
    instance = PostgisLoader(dsn=DSN)
    instance.connect()
    yield instance
    instance.close()


@pytest.fixture(scope="module")
def loaded(loader: PostgisLoader, fixture_dir: Path):
    """执行 DDL 并导入合成数据。"""
    loader.apply_ddl(PROJECT_ROOT / "db" / "ddl")
    stats = loader.load_fixtures(fixture_dir)
    return stats


def test_ddl_is_idempotent(loader: PostgisLoader) -> None:
    """DDL 重复执行不报错（Flyway 迁移前置条件）。"""
    executed = loader.apply_ddl(PROJECT_ROOT / "db" / "ddl")
    assert len(executed) >= 5


def test_fixtures_loaded(loaded) -> None:
    """合成数据应完整入库。"""
    assert loaded["pois"] == 1500
    assert loaded["population_density"] == 8
    assert loaded["rent_samples"] == 420
    assert loaded["transport_stations"] == 160
    assert loaded["competitors"] == 320


def test_load_is_idempotent(loader: PostgisLoader, fixture_dir: Path, loaded) -> None:
    """重复导入不应产生重复行（增量幂等）。"""
    counts_before = loader.count_rows()
    loader.load_fixtures(fixture_dir)
    counts_after = loader.count_rows()
    assert counts_before == counts_after


def test_radius_functions_return_expected_ranges(loader: PostgisLoader) -> None:
    """500m / 1km / 3km 半径圈查询结果应单调不减。"""
    lon, lat = 121.4737, 31.2304
    counts = [len(loader.pois_within_radius(lon, lat, radius)) for radius in (500, 1000, 3000)]
    assert counts[0] <= counts[1] <= counts[2]
    assert counts[0] > 0


def test_radius_query_filters_by_category(loader: PostgisLoader) -> None:
    """业态过滤应生效。"""
    lon, lat = 121.4737, 31.2304
    rows = loader.pois_within_radius(lon, lat, 3000, category="餐饮")
    assert rows
    assert all(row["category"] == "餐饮" for row in rows)


def test_radius_query_returns_data_source_flag(loader: PostgisLoader) -> None:
    """结果必须带 data_source（FIXTURE / LIVE）真实性标识。"""
    rows = loader.pois_within_radius(121.4737, 31.2304, 500)
    assert rows
    assert all(row["data_source"] in ("LIVE", "FIXTURE") for row in rows)
    assert all(row["data_source"] == "FIXTURE" for row in rows)


def test_distance_meters_are_consistent(loader: PostgisLoader) -> None:
    """distance_m 应落在半径范围内且单位为米。"""
    rows = loader.pois_within_radius(121.4737, 31.2304, 500)
    assert rows
    assert all(0 <= row["distance_m"] <= 500 for row in rows)


def test_category_stats_function(loader: PostgisLoader) -> None:
    """业态统计函数应返回各业态数量。"""
    stats = loader.category_stats_within_radius(121.4737, 31.2304, 1000)
    assert stats
    assert sum(item["poi_count"] for item in stats) > 0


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
        cursor.execute("EXPLAIN (COSTS OFF) SELECT * FROM pois_within_3km(121.4737, 31.2304)")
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
