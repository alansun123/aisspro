"""Redis 集成测试（真实 Redis + 真实 PostGIS，必须真实执行）。

连接信息来源（见 ``tests/conftest.py``）：``REDIS_TEST_URL`` / ``REDIS_URL`` /
``REDIS_HOST`` + ``REDIS_PORT``，与 CI job env 同名。

本模块全部用例带 ``integration`` marker；显式 ``-m integration`` 运行时，
Redis 或 PostGIS 不可用一律失败，不允许 skip 后退出码 0。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.storage.cache import RadiusQueryCache  # noqa: E402
from src.storage.postgis import PostgisLoader  # noqa: E402

pytestmark = pytest.mark.integration

#: 测试专用命名空间，避免污染真实缓存
NAMESPACE = "aisspro:itest:poi-radius"
#: 其他命名空间样本，用于验证失效不越界
FOREIGN_NAMESPACE = "aisspro:itest:foreign"

CENTER_LON = 121.4737
CENTER_LAT = 31.2304


@pytest.fixture(scope="module")
def cache(redis_url: str):
    """真实 Redis 缓存实例（进入前清场，退出后清理）。"""
    instance = RadiusQueryCache(url=redis_url, namespace=NAMESPACE, ttl_seconds=60)
    assert instance.available, "Redis 客户端不可用（未安装 redis 包？）"
    assert instance.ping(), f"Redis 不可连通: {redis_url}"
    instance.invalidate()
    yield instance
    instance.invalidate()
    instance.close()


@pytest.fixture(scope="module")
def loader(postgis_dsn: str):
    """已执行 DDL 并导入合成数据的 PostGIS 入库器。"""
    instance = PostgisLoader(dsn=postgis_dsn)
    instance.connect()
    instance.apply_ddl(PROJECT_ROOT / "db" / "ddl")
    instance.load_fixtures(PROJECT_ROOT / "data" / "fixtures")
    yield instance
    instance.close()


def test_redis_ping(cache: RadiusQueryCache) -> None:
    """Redis 必须真实可达。"""
    assert cache.ping() is True


def test_set_and_get_roundtrip(cache: RadiusQueryCache) -> None:
    """写入后原样读回（含中文字段）。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 500)
    rows = [{"id": 1, "name": "人民广场", "distance_m": 12.5, "data_source": "FIXTURE"}]
    assert cache.set(key, rows) is True
    assert cache.get(key) == rows


def test_ttl_is_applied(cache: RadiusQueryCache) -> None:
    """键必须带 TTL（不产生永久陈旧缓存）。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 1000)
    cache.set(key, [{"id": 1}], ttl_seconds=60)
    ttl = cache.client.ttl(key)
    assert 0 < ttl <= 60


def test_key_expires(cache: RadiusQueryCache) -> None:
    """到期后应自动失效。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 3000)
    cache.set(key, [{"id": 1}], ttl_seconds=1)
    assert cache.get(key) is not None
    time.sleep(1.3)
    assert cache.get(key) is None


def test_invalidate_only_touches_own_namespace(cache: RadiusQueryCache) -> None:
    """按命名空间失效，不得误删其他命名空间的键。"""
    mine = cache.build_key(CENTER_LON, CENTER_LAT, 500)
    foreign = f"{FOREIGN_NAMESPACE}:keep"
    cache.set(mine, [{"id": 1}])
    cache.client.setex(foreign, 60, "[]")
    try:
        deleted = cache.invalidate()
        assert deleted >= 1
        assert cache.get(mine) is None
        assert cache.client.get(foreign) is not None
    finally:
        cache.client.delete(foreign)


def test_miss_then_hit_avoids_second_database_query(
    cache: RadiusQueryCache,
    loader: PostgisLoader,
) -> None:
    """首次未命中查库并回填，二次命中不再触库（端到端链路）。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 500)
    calls: List[int] = []

    def query() -> List[Dict[str, Any]]:
        calls.append(1)
        return loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)

    first, hit_first = cache.get_or_set(key, query)
    second, hit_second = cache.get_or_set(key, query)

    assert hit_first is False
    assert hit_second is True
    assert len(calls) == 1
    assert first == json.loads(json.dumps(first, ensure_ascii=False, default=str))
    assert second == first
    assert first, "500m 半径查询结果不应为空"


def test_cached_payload_preserves_data_source_flag(
    cache: RadiusQueryCache,
    loader: PostgisLoader,
) -> None:
    """缓存不得改写数据真实性标识：命中结果仍带 data_source=FIXTURE。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 1000)
    fresh = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000)
    cache.set(key, fresh)
    cached = cache.get(key)
    assert cached is not None
    assert all(row["data_source"] == "FIXTURE" for row in cached)
    assert all(row["source"] == "FIXTURE" for row in cached)
    assert [row["id"] for row in cached] == [row["id"] for row in fresh]


def test_cached_payload_matches_fresh_query(
    cache: RadiusQueryCache,
    loader: PostgisLoader,
) -> None:
    """缓存内容与实时查询逐条一致（距离与业态不被改写）。"""
    key = cache.build_key(CENTER_LON, CENTER_LAT, 1000, category="餐饮")
    fresh = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000, category="餐饮")
    cache.set(key, fresh)
    cached = cache.get(key)
    assert cached == json.loads(json.dumps(fresh, ensure_ascii=False, default=str))


def test_different_query_shapes_do_not_collide(
    cache: RadiusQueryCache,
    loader: PostgisLoader,
) -> None:
    """不同半径 / 业态的缓存键互不串味。"""
    key_500 = cache.build_key(CENTER_LON, CENTER_LAT, 500)
    key_1km = cache.build_key(CENTER_LON, CENTER_LAT, 1000)
    rows_500 = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 500)
    rows_1km = loader.pois_within_radius(CENTER_LON, CENTER_LAT, 1000)
    cache.set(key_500, rows_500)
    cache.set(key_1km, rows_1km)
    assert len(cache.get(key_500)) == len(rows_500)
    assert len(cache.get(key_1km)) == len(rows_1km)
    assert len(cache.get(key_1km)) >= len(cache.get(key_500))
