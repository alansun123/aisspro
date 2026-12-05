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


def test_response_escapes_angle_brackets_in_json(backend_client, auth_headers) -> None:
    """断言：`<` `>` 在 JSON 字符串中被转义为 Unicode 序列，不以裸字符落入 HTML 上下文。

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
    assert "<img" not in response.text, f"响应中出现未转义的裸标签：{response.text[:300]}"
    assert "\\u003c" in response.text, "Jackson 未对尖括号做 Unicode 转义"
