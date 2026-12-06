"""半径查询缓存（Redis）单元测试 —— 不需要真实 Redis。

用内存假客户端验证键构造、读写、TTL、失效与「后端不可用时降级为直通」的语义；
真实 Redis 的连通性与端到端链路见 ``tests/test_redis_integration.py``。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.storage.cache import RadiusQueryCache, resolve_redis_url  # noqa: E402


class FakeRedis:
    """最小可用的内存 Redis 假客户端（覆盖本模块用到的命令）。"""

    def __init__(self) -> None:
        self.store: Dict[str, str] = {}
        self.ttls: Dict[str, int] = {}
        self.closed = False

    def ping(self) -> bool:
        return True

    def get(self, key: str) -> Optional[str]:
        return self.store.get(key)

    def setex(self, key: str, ttl: int, value: str) -> bool:
        self.store[key] = value
        self.ttls[key] = int(ttl)
        return True

    def delete(self, key: str) -> int:
        self.ttls.pop(key, None)
        return 1 if self.store.pop(key, None) is not None else 0

    def scan_iter(self, match: str = "*", count: int = 100) -> Iterator[str]:
        prefix = match[:-1] if match.endswith("*") else match
        for key in list(self.store):
            if key.startswith(prefix):
                yield key

    def close(self) -> None:
        self.closed = True


class BrokenRedis(FakeRedis):
    """所有命令都抛错的假客户端，用于验证降级行为。"""

    def ping(self) -> bool:
        raise RuntimeError("backend down")

    def get(self, key: str) -> Optional[str]:
        raise RuntimeError("backend down")

    def setex(self, key: str, ttl: int, value: str) -> bool:
        raise RuntimeError("backend down")

    def scan_iter(self, match: str = "*", count: int = 100) -> Iterator[str]:
        raise RuntimeError("backend down")


@pytest.fixture()
def fake_client() -> FakeRedis:
    """内存假客户端。"""
    return FakeRedis()


@pytest.fixture()
def cache(fake_client: FakeRedis) -> RadiusQueryCache:
    """注入假客户端的缓存实例。"""
    return RadiusQueryCache(namespace="aisspro:test", ttl_seconds=120, client=fake_client)


def test_build_key_is_deterministic(cache: RadiusQueryCache) -> None:
    """同一查询参数必须得到同一个键。"""
    first = cache.build_key(121.4737, 31.2304, 500)
    second = cache.build_key(121.4737, 31.2304, 500)
    assert first == second
    assert first.startswith("aisspro:test:")


def test_build_key_separates_query_shapes(cache: RadiusQueryCache) -> None:
    """半径 / 业态 / 条数上限 / 中心点任一不同，键必须不同。"""
    base = cache.build_key(121.4737, 31.2304, 500)
    assert base != cache.build_key(121.4737, 31.2304, 1000)
    assert base != cache.build_key(121.4737, 31.2304, 500, category="餐饮")
    assert base != cache.build_key(121.4737, 31.2304, 500, limit=10)
    assert base != cache.build_key(121.4800, 31.2304, 500)


def test_build_key_rounds_coordinates(cache: RadiusQueryCache) -> None:
    """亚米级抖动（< 1e-6 度）应折叠为同一键，避免缓存被无意义打散。"""
    assert cache.build_key(121.4737000, 31.2304, 500) == cache.build_key(121.4737001, 31.2304, 500)


def test_set_and_get_roundtrip(cache: RadiusQueryCache) -> None:
    """写入后应能原样读回（含中文字段）。"""
    rows = [{"id": 1, "name": "人民广场", "distance_m": 12.5, "data_source": "FIXTURE"}]
    key = cache.build_key(121.4737, 31.2304, 500)
    assert cache.set(key, rows) is True
    assert cache.get(key) == rows


def test_get_returns_none_on_miss(cache: RadiusQueryCache) -> None:
    """未命中返回 ``None``。"""
    assert cache.get(cache.build_key(121.0, 31.0, 500)) is None


def test_set_applies_default_ttl(cache: RadiusQueryCache, fake_client: FakeRedis) -> None:
    """写入必须带 TTL（避免陈旧结果永久驻留）。"""
    key = cache.build_key(121.4737, 31.2304, 500)
    cache.set(key, [{"id": 1}])
    assert fake_client.ttls[key] == 120


def test_set_ttl_override(cache: RadiusQueryCache, fake_client: FakeRedis) -> None:
    """显式 TTL 覆盖默认值。"""
    key = cache.build_key(121.4737, 31.2304, 500)
    cache.set(key, [{"id": 1}], ttl_seconds=5)
    assert fake_client.ttls[key] == 5


def test_get_tolerates_corrupt_payload(cache: RadiusQueryCache, fake_client: FakeRedis) -> None:
    """脏数据不应让查询链路崩溃。"""
    key = cache.build_key(121.4737, 31.2304, 500)
    fake_client.store[key] = "{not-json"
    assert cache.get(key) is None
    fake_client.store[key] = json.dumps({"not": "a list"})
    assert cache.get(key) is None


def test_get_or_set_computes_once_then_hits(cache: RadiusQueryCache) -> None:
    """首次未命中执行计算并回填，二次必须命中且不再计算。"""
    calls: List[int] = []

    def compute() -> List[Dict[str, Any]]:
        calls.append(1)
        return [{"id": 7, "name": "缓存样本"}]

    key = cache.build_key(121.4737, 31.2304, 500)
    first, hit_first = cache.get_or_set(key, compute)
    second, hit_second = cache.get_or_set(key, compute)
    assert hit_first is False
    assert hit_second is True
    assert first == second
    assert len(calls) == 1


def test_invalidate_only_touches_own_namespace(
    cache: RadiusQueryCache, fake_client: FakeRedis
) -> None:
    """整体失效不得误删其他命名空间的键。"""
    mine = cache.build_key(121.4737, 31.2304, 500)
    other = "aisspro:other:121.473700:31.230400:500:*:1000"
    cache.set(mine, [{"id": 1}])
    fake_client.store[other] = "[]"
    deleted = cache.invalidate()
    assert deleted == 1
    assert cache.get(mine) is None
    assert other in fake_client.store


def test_keys_lists_own_namespace(cache: RadiusQueryCache) -> None:
    """``keys()`` 只返回本命名空间的键。"""
    key = cache.build_key(121.4737, 31.2304, 500)
    cache.set(key, [{"id": 1}])
    assert cache.keys() == [key]


def test_unavailable_backend_degrades_to_passthrough() -> None:
    """未配置 Redis 时必须直通：不缓存、不抛错。"""
    cache = RadiusQueryCache(url="")
    assert cache.available is False
    assert cache.ping() is False
    key = cache.build_key(121.4737, 31.2304, 500)
    assert cache.set(key, [{"id": 1}]) is False
    assert cache.get(key) is None
    assert cache.invalidate() == 0
    assert cache.keys() == []
    value, hit = cache.get_or_set(key, lambda: [{"id": 2}])
    assert hit is False
    assert value == [{"id": 2}]


def test_broken_backend_does_not_break_query_path() -> None:
    """后端故障时读写与失效都应静默降级，主链路不受影响。"""
    cache = RadiusQueryCache(namespace="aisspro:test", client=BrokenRedis())
    key = cache.build_key(121.4737, 31.2304, 500)
    assert cache.ping() is False
    assert cache.get(key) is None
    assert cache.set(key, [{"id": 1}]) is False
    assert cache.invalidate() == 0
    value, hit = cache.get_or_set(key, lambda: [{"id": 3}])
    assert hit is False
    assert value == [{"id": 3}]


def test_injected_client_is_not_closed(cache: RadiusQueryCache, fake_client: FakeRedis) -> None:
    """注入的客户端由调用方管理，``close()`` 不应关闭它。"""
    cache.close()
    assert fake_client.closed is False


def test_resolve_redis_url_prefers_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    """``REDIS_URL`` 优先于分项环境变量。"""
    monkeypatch.setenv("REDIS_URL", "redis://explicit:6379/3")
    monkeypatch.setenv("REDIS_HOST", "localhost")
    assert resolve_redis_url() == "redis://explicit:6379/3"


def test_resolve_redis_url_from_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    """未给 ``REDIS_URL`` 时按分项拼装；无任何配置返回空串。"""
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("REDIS_HOST", raising=False)
    assert resolve_redis_url() == ""
    monkeypatch.setenv("REDIS_HOST", "localhost")
    monkeypatch.setenv("REDIS_PORT", "6379")
    assert resolve_redis_url() == "redis://localhost:6379/0"
