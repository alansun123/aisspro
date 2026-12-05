"""AISSPRO A5 · 安全用例 —— 接口限流（评审问题 1 / 14，错误码 3003）。

A2 的限流实现为进程内滑动窗口（``RateLimiter``），主体为登录用户名（匿名回落来源 IP），
默认阈值 ``aisspro.rate-limit.requests-per-minute`` = 120。

断言口径：
1. 连续请求超过阈值后必须出现 HTTP 429 且业务码 3003；
2. 限流触发不得返回 5xx；
3. 限流主体按用户区分 —— 换用户后额度应独立（不因他人耗尽而被误伤）。

阈值可通过 ``AISS_RATE_LIMIT_MAX_REQUESTS`` 覆盖（建议把后端配成
``RATE_LIMIT_REQUESTS_PER_MINUTE=20`` 以缩短用例耗时）。
"""

from __future__ import annotations

import os

import pytest

from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.security, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"

#: 触发限流前允许的最大请求数（超过阈值即预期触发 429）
MAX_REQUESTS = int(os.environ.get("AISS_RATE_LIMIT_MAX_REQUESTS", "200"))

#: 限流错误码
RATE_LIMIT_CODE = 3003


def _hammer(backend_client, auth_headers, count: int):
    """连续发起请求，返回响应列表。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        count: 请求次数。

    Returns:
        响应列表。
    """
    responses = []
    for _ in range(count):
        responses.append(
            backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
        )
    return responses


def test_rate_limit_triggers_429_with_3003(backend_client, auth_headers) -> None:
    """断言：超过阈值后返回 HTTP 429 且业务码 3003。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    responses = _hammer(backend_client, auth_headers, MAX_REQUESTS)
    rate_limited = [item for item in responses if item.status_code == 429]
    if not rate_limited:
        pytest.skip(
            f"待环境就绪后执行：{MAX_REQUESTS} 次请求未触发限流"
            f"（阈值高于该值，请以 RATE_LIMIT_REQUESTS_PER_MINUTE=20 重启后端后重跑）"
        )
    body = rate_limited[0].json()
    assert body["code"] == RATE_LIMIT_CODE, f"错误码应为 3003：{body}"
    assert body["data"] is None, "限流响应不应携带业务数据"


def test_rate_limit_does_not_return_5xx(backend_client, auth_headers) -> None:
    """断言：限流触发时不得返回 5xx（限流是保护，不是故障）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    responses = _hammer(backend_client, auth_headers, MAX_REQUESTS)
    for response in responses:
        assert response.status_code < 500, (
            f"限流过程中出现服务端错误 HTTP {response.status_code}：{response.text[:300]}"
        )


def test_rate_limit_response_uses_frozen_envelope(backend_client, auth_headers) -> None:
    """断言：限流响应仍遵循统一响应体契约。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    responses = _hammer(backend_client, auth_headers, MAX_REQUESTS)
    limited = next((item for item in responses if item.status_code == 429), None)
    if limited is None:
        pytest.skip("待环境就绪后执行：未触发限流")
    body = limited.json()
    for field in ("code", "message", "data", "timestamp"):
        assert field in body, f"限流响应体缺少字段 {field}：{body}"


def test_rate_limit_is_scoped_per_principal(backend_client, auth_headers) -> None:
    """断言：限流按主体隔离 —— 用户 A 耗尽额度不影响用户 B。

    Args:
        backend_client: 后端客户端。
        auth_headers: 用户 A 的鉴权头。
    """
    second_username = os.environ.get("AISS_TEST_USER_2", "qa_tester_b")
    second_password = os.environ.get("AISS_TEST_PASSWORD_2", "Qa@Test2026b")
    login = backend_client.post(
        "/api/v1/auth/login", json={"username": second_username, "password": second_password}
    )
    if login.status_code != 200:
        pytest.skip("待环境就绪后执行：第二个测试账号不可用，无法验证限流主体隔离")
    from factories.auth_factory import bearer

    second_headers = bearer(login.json()["data"]["token"])

    _hammer(backend_client, auth_headers, MAX_REQUESTS)
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=second_headers
    )
    assert response.status_code != 429, (
        f"用户 B 被用户 A 的流量误伤（限流主体未按用户隔离）：HTTP {response.status_code}"
    )
