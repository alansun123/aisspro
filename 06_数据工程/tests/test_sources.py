"""数据源适配层单元测试（可插拔 + fixture 回退）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.sources.amap_poi import AmapPoiAdapter
from src.sources.base import (
    DATA_SOURCE_FIXTURE,
    DATA_SOURCE_LIVE,
    FixtureNotFoundError,
    build_registry,
)
from src.sources.competitor import CompetitorAdapter
from src.sources.nbs_population import NbsPopulationAdapter
from src.sources.transport import TransportAdapter

ALL_KEYS = ("amap_poi", "baidu_poi", "nbs_population", "transport", "competitor")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch) -> None:
    """清除外部数据源密钥，保证测试默认处于 FIXTURE 模式。"""
    for key in ("AMAP_API_KEY", "BAIDU_API_KEY", "NBS_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def test_registry_contains_all_adapters() -> None:
    """注册表应包含 5 个适配器。"""
    registry = build_registry()
    assert len(registry) == len(ALL_KEYS)
    for key in ALL_KEYS:
        assert key in registry
        assert registry.get(key) is not None


def test_all_adapters_declare_four_interface_methods() -> None:
    """适配器必须实现 fetch / normalize / schema / available 四个接口方法。"""
    registry = build_registry()
    for adapter in registry.all():
        for method in ("fetch", "normalize", "schema", "available"):
            assert callable(getattr(adapter, method))


def test_missing_key_falls_back_to_fixture() -> None:
    """密钥缺失时 available=False 且 data_source=FIXTURE。"""
    registry = build_registry()
    for adapter in registry.all():
        assert adapter.available() is False
        assert adapter.data_source == DATA_SOURCE_FIXTURE
        status = adapter.status()
        assert status.env_configured is False
        assert "FIXTURE" in status.reason


def test_key_present_switches_to_live_without_code_change(monkeypatch) -> None:
    """配置密钥后自动切换 LIVE 模式（无需改代码）。"""
    monkeypatch.setenv("AMAP_API_KEY", "unit-test-key")
    monkeypatch.setenv("BAIDU_API_KEY", "unit-test-key")
    monkeypatch.setenv("NBS_API_KEY", "unit-test-key")
    registry = build_registry()
    for adapter in registry.all():
        assert adapter.available() is True
        assert adapter.data_source == DATA_SOURCE_LIVE


def test_poi_adapters_return_fixture_records(fixture_dir: Path) -> None:
    """FIXTURE 模式下 POI 适配器应返回合成记录且列结构一致。"""
    registry = build_registry()
    amap = registry.get("amap_poi").fetch_normalized()
    baidu = registry.get("baidu_poi").fetch_normalized()
    assert amap and baidu
    for record in amap + baidu:
        assert record["data_source"] == DATA_SOURCE_FIXTURE
        assert record["source"] == "FIXTURE"
        assert record["category"] in (
            "餐饮",
            "零售",
            "医疗",
            "教育",
            "交通",
            "办公",
            "休闲娱乐",
            "居住",
        )
        assert -180 <= record["longitude"] <= 180
        assert -90 <= record["latitude"] <= 90
    assert set(amap[0].keys()) == set(baidu[0].keys())


def test_poi_adapters_partition_fixture_by_origin(monkeypatch, fixture_dir: Path) -> None:
    """高德 / 百度适配器分别返回 fixture 中不同来源口径的记录。"""
    registry = build_registry()
    amap = registry.get("amap_poi").fetch_normalized()
    baidu = registry.get("baidu_poi").fetch_normalized()
    assert {r["origin_hint"] for r in amap} == {"AMAP"}
    assert {r["origin_hint"] for r in baidu} == {"BAIDU"}
    assert not ({r["poi_key"] for r in amap} & {r["poi_key"] for r in baidu})


def test_population_adapter_returns_fixture(fixture_dir: Path) -> None:
    """人口适配器 FIXTURE 模式返回合成人口记录。"""
    adapter = NbsPopulationAdapter()
    records = adapter.fetch_normalized()
    assert records
    for record in records:
        assert record["data_source"] == DATA_SOURCE_FIXTURE
        assert record["population_density"] > 0
        assert 0 <= record["age_0_14_pct"] <= 100


def test_transport_adapter_returns_fixture(fixture_dir: Path) -> None:
    """交通适配器 FIXTURE 模式返回合成站点记录。"""
    adapter = TransportAdapter()
    records = adapter.fetch_normalized()
    assert records
    for record in records:
        assert record["station_type"] in ("地铁", "公交", "停车场")
        assert record["data_source"] == DATA_SOURCE_FIXTURE


def test_competitor_adapter_returns_fixture(fixture_dir: Path) -> None:
    """竞品适配器 FIXTURE 模式返回合成竞品记录（6 值 brand_type）。"""
    adapter = CompetitorAdapter()
    records = adapter.fetch_normalized()
    assert records
    for record in records:
        assert record["brand_type"] in ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")
        assert record["data_source"] == DATA_SOURCE_FIXTURE


def test_adapter_schema_is_json_serializable() -> None:
    """每个适配器的 schema() 应返回可序列化的 JSON Schema。"""
    import json

    registry = build_registry()
    for adapter in registry.all():
        schema = adapter.schema()
        assert schema["type"] == "array"
        assert "items" in schema
        json.dumps(schema, ensure_ascii=False)


def test_missing_fixture_raises_clear_error(tmp_path: Path) -> None:
    """fixture 缺失时应抛出明确的 FixtureNotFoundError。"""
    adapter = AmapPoiAdapter(fixture_dir=tmp_path)
    with pytest.raises(FixtureNotFoundError):
        adapter.fetch_normalized()


def test_adapter_reads_secret_from_environment(monkeypatch) -> None:
    """密钥读取应优先实时环境变量。"""
    monkeypatch.setenv("AMAP_API_KEY", "abc123")
    adapter = AmapPoiAdapter()
    assert adapter._secret("AMAP_API_KEY") == "abc123"
    assert adapter._secret("BAIDU_API_KEY") == ""
