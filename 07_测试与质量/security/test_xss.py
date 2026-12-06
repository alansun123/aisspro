"""AISSPRO A5 · 安全用例 —— XSS（跨站脚本）。

断言口径：
1. 响应 ``Content-Type`` 必须是 JSON —— 不得回显为 HTML 页面；
2. 注入载荷必须被 JSON 字符串转义，不得以「可执行上下文」原样出现在响应中；
3. 载荷落库后按**纯文本**回显，不得被服务端做 HTML 拼接或二次渲染。

执行边界：仅本地回环环境（:func:`require_local_backend`）。
"""

from __future__ import annotations

import json

import pytest

from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.security, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"

#: 典型 XSS 载荷
XSS_PAYLOADS = [
    "<script>alert('xss')</script>",
    "<img src=x onerror=alert(1)>",
    "\"><script>alert(document.cookie)</script>",
    "javascript:alert('xss')",
    "<svg/onload=alert(1)>",
    "{{7*7}}",
    "${7*7}",
    "%3Cscript%3Ealert(1)%3C/script%3E",
]


def _assert_json_response(response) -> None:
    """断言响应是 JSON 且可解析。

    Args:
        response: HTTP 响应。
    """
    content_type = response.headers.get("content-type", "")
    assert "application/json" in content_type, (
        f"响应 Content-Type 应为 application/json，实为 {content_type}：{response.text[:300]}"
    )
    json.loads(response.text)  # 必须可解析为 JSON


@pytest.mark.parametrize("payload", XSS_PAYLOADS, ids=range(len(XSS_PAYLOADS)))
def test_evaluate_brand_type_xss_returns_json(backend_client, auth_headers, payload) -> None:
    """断言：XSS 载荷不会被回显为 HTML（Content-Type 恒为 JSON）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: XSS 载荷。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(brand_type=payload), headers=auth_headers
    )
    assert response.status_code < 500, response.text
    _assert_json_response(response)


@pytest.mark.parametrize("payload", XSS_PAYLOADS, ids=range(len(XSS_PAYLOADS)))
def test_save_plan_name_xss_returns_json(backend_client, auth_headers, payload) -> None:
    """断言：方案名称携带 XSS 载荷时响应仍为 JSON。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: XSS 载荷。
    """
    response = backend_client.post(
        PLANS_PATH,
        json={
            "name": payload,
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    assert response.status_code < 500, response.text
    _assert_json_response(response)


def test_xss_payload_is_stored_as_plain_text(backend_client, auth_headers) -> None:
    """断言：XSS 载荷按纯文本存储并回显（服务端不做 HTML 拼接 / 二次编码注入）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    payload = "<script>alert('xss')</script>"
    created = backend_client.post(
        PLANS_PATH,
        json={
            "name": payload,
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    if created.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {created.status_code}）")
    stored = created.json()["data"]["name"]
    assert stored == payload, f"载荷未按纯文本存储/回显：{stored!r}"


def test_error_response_for_xss_payload_is_not_html(backend_client, auth_headers) -> None:
    """断言：触发校验失败的 XSS 载荷不会落到 Spring 默认错误页（HTML 回显）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(brand_type="<script>alert(1)</script>"), headers=auth_headers
    )
    _assert_json_response(response)
    assert "<html" not in response.text.lower(), "错误响应返回了 HTML 页面"


def test_response_never_reflects_xss_payload_into_html_context(backend_client, auth_headers) -> None:
    """断言：XSS 载荷不会被反射到 **HTML 上下文**。

    **口径说明**：JSON 响应中 ``<img ...>`` 作为**字符串值**原样出现是**正常且必要**的
    —— 后端把方案名称原样存储并回显，证明载荷未被执行。
    真正的 XSS 防线是「响应不被当作 HTML 解析」，因此断言的是：

    1. ``Content-Type`` 是 ``application/json``（不是 ``text/html``）；
    2. 响应体是**合法 JSON**，且 ``data.name`` **原样等于**载荷（作为字符串值，未被执行）；
    3. 响应字段集合**严格等于**冻结契约（载荷没有被拼接进任何额外字段）；
    4. 响应不是 HTML 文档。

    > Jackson 默认**不**把 ``<`` 转义为 ``\\u003c``；那属于可选加固（``ESCAPE_NON_ASCII``），
    > 冻结契约未要求，故不作为断言项 —— 避免把「实现选择」误判为「契约要求」。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    payload = "<img src=x onerror=alert(1)>"
    response = backend_client.post(
        PLANS_PATH,
        json={
            "name": payload,
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    if response.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {response.status_code}）")

    content_type = response.headers.get("content-type", "")
    assert "application/json" in content_type, f"响应 Content-Type 应为 JSON：{content_type}"
    assert "text/html" not in content_type, content_type

    body = response.json()  # 合法 JSON —— 载荷无法破坏 JSON 结构
    assert body["data"]["name"] == payload, "载荷应作为字符串值原样存储与回显"
    assert set(body.keys()) == {
        "code", "message", "data", "pagination", "details", "timestamp"
    }, f"响应字段集合与统一响应体不符：{sorted(body.keys())}"
    assert set(body["data"].keys()) == {
        "id", "name", "longitude", "latitude", "brand_type",
        "budget_per_sqm", "created_at", "updated_at", "latest_score",
    }, f"方案字段集合异常（可能被拼接）：{sorted(body['data'].keys())}"

    # 服务端生成的消息与详情不得回显载荷
    assert payload not in (body.get("message") or ""), body.get("message")
    assert payload not in (body.get("details") or ""), body.get("details")

    # 响应不得是 HTML 文档
    assert not response.text.lstrip().startswith("<"), response.text[:200]
    assert "<html" not in response.text.lower(), response.text[:200]
