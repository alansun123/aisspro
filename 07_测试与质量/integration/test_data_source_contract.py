"""AISSPRO A5 · 集成测试 —— 数据真实性标记（data_source）。

契约来源：看板「数据真实性标记」——
> 任何响应的 ``data_source`` 必须标注 ``FIXTURE``（合成数据）或 ``LIVE``（真实 API），二者不可混淆。
> 合成数据一律在代码与文档中标注 ``SYNTHETIC DATA``。

本迭代外部数据源密钥未提供（看板 D2），数据层固定回退 fixture，
因此在当前配置下响应**必须**是 ``FIXTURE``；若出现 ``LIVE``，说明服务端把合成数据
冒充成真实数据，属于高等级缺陷。
"""

from __future__ import annotations

import pytest

from factories.evaluate_factory import DATA_SOURCE_MARKERS, evaluate_request

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
POI_QUERY_PATH = "/api/v1/data/poi"


def test_evaluate_data_source_value_in_allowed_domain(backend_client, auth_headers) -> None:
    """断言：data_source 取值只能是 FIXTURE 或 LIVE。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert candidate["data_source"] in DATA_SOURCE_MARKERS, candidate


def test_evaluate_data_source_is_consistent_across_candidates(backend_client, auth_headers) -> None:
    """断言：同一次响应内所有候选点位的 data_source 一致（不得一半 FIXTURE 一半 LIVE）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
    assert response.status_code == 200, response.text
    sources = {candidate["data_source"] for candidate in response.json()["data"]["candidates"]}
    assert len(sources) == 1, f"同一次响应出现混合数据来源：{sources}"


def test_evaluate_without_live_credentials_reports_fixture(backend_client, auth_headers) -> None:
    """断言：无外部密钥时（当前迭代固定回退 fixture），data_source 必须是 FIXTURE。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
    assert response.status_code == 200, response.text
    for candidate in response.json()["data"]["candidates"]:
        assert candidate["data_source"] == "FIXTURE", (
            f"当前未配置任何外部数据源密钥，合成数据不得标注为 LIVE：{candidate}"
        )


def test_poi_query_reports_data_source(backend_client, auth_headers) -> None:
    """断言：接口 3（POI 查询）同样标注 data_source。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.get(
        POI_QUERY_PATH,
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 500},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    items = body.get("data") or []
    assert isinstance(items, list), body
    for item in items:
        assert "data_source" in item, f"POI 查询结果缺少 data_source：{item}"
        assert item["data_source"] in DATA_SOURCE_MARKERS, item
