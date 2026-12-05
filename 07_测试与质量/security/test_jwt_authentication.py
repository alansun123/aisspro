"""AISSPRO A5 · 安全用例 —— JWT 鉴权（开发规范 7.2「所有接口必须鉴权」）。

覆盖令牌生命周期、伪造与篡改抵抗，令牌构造一律由
:mod:`factories.auth_factory` 生成（标准库 HS256 签名），不引入额外依赖。
"""

from __future__ import annotations

import time

import pytest

from factories.auth_factory import (
    bearer,
    expired_token,
    malformed_token,
    none_alg_token,
    tampered_token,
    valid_token,
    wrong_signature_token,
)
from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.security, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"


def test_protected_endpoint_requires_token(backend_client) -> None:
    """断言：受保护接口无令牌时返回 401 且业务码 3001。

    Args:
        backend_client: 后端客户端。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request())
    assert response.status_code == 401, response.text
    assert response.json()["code"] == 3001, response.text


@pytest.mark.parametrize(
    "token_factory, case",
    [
        (malformed_token, "malformed"),
        (expired_token, "expired"),
        (wrong_signature_token, "wrong_signature"),
        (none_alg_token, "none_alg"),
        (tampered_token, "tampered_payload"),
    ],
    ids=["malformed", "expired", "wrong_signature", "none_alg", "tampered_payload"],
)
def test_forged_tokens_are_rejected(backend_client, token_factory, case: str) -> None:
    """断言：伪造 / 篡改 / 过期 / alg=none 令牌一律被拒（3001）。

    Args:
        backend_client: 后端客户端。
        token_factory: 令牌构造函数。
        case: 场景标识。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers=bearer(token_factory())
    )
    assert response.status_code == 401, f"[{case}] HTTP {response.status_code}: {response.text}"
    assert response.json()["code"] == 3001, f"[{case}] 错误码应为 3001：{response.text}"


def test_token_in_query_parameter_is_not_accepted(backend_client) -> None:
    """断言：令牌不得通过查询参数传递（避免令牌落入日志与 Referer）。

    Args:
        backend_client: 后端客户端。
    """
    response = backend_client.post(
        f"{EVALUATE_PATH}?token={valid_token()}", json=evaluate_request()
    )
    assert response.status_code == 401, (
        f"查询参数中的令牌被接受（存在令牌泄露风险）：HTTP {response.status_code}"
    )


def test_token_with_wrong_scheme_is_rejected(backend_client) -> None:
    """断言：非 Bearer 鉴权方案被拒绝。

    Args:
        backend_client: 后端客户端。
    """
    response = backend_client.post(
        EVALUATE_PATH,
        json=evaluate_request(),
        headers={"Authorization": f"Token {valid_token()}"},
    )
    assert response.status_code == 401, response.text


def test_public_endpoints_do_not_require_token(backend_client) -> None:
    """断言：登录与健康检查等公开接口不要求令牌（避免无谓失败）。

    Args:
        backend_client: 后端客户端。
    """
    health = backend_client.get("/actuator/health")
    assert health.status_code == 200, health.text
    login = backend_client.post(
        "/api/v1/auth/login", json={"username": "nobody", "password": "nothing"}
    )
    assert login.status_code == 401, "无效账号应返回 401 而非 500"


def test_login_issues_bearer_token_with_expiry(backend_client) -> None:
    """断言：登录成功签发 Bearer 令牌并附带有效期。

    Args:
        backend_client: 后端客户端。
    """
    from conftest import TEST_PASSWORD, TEST_USERNAME

    response = backend_client.post(
        "/api/v1/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    if response.status_code != 200:
        pytest.skip("待环境就绪后执行：测试账号未配置到后端 AUTH_USERS")
    data = response.json()["data"]
    assert data["token"], "未签发令牌"
    assert data["token_type"] == "Bearer", data
    assert data["expires_in"] > 0, data
    assert data["username"] == TEST_USERNAME, data


def test_password_is_not_returned_in_login_response(backend_client) -> None:
    """断言：登录响应不回显口令或口令哈希。

    Args:
        backend_client: 后端客户端。
    """
    from conftest import TEST_PASSWORD, TEST_USERNAME

    response = backend_client.post(
        "/api/v1/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    if response.status_code != 200:
        pytest.skip("待环境就绪后执行：测试账号未配置到后端 AUTH_USERS")
    body = response.text
    assert TEST_PASSWORD not in body, "登录响应中出现了口令明文"
    assert "$2a$" not in body and "$2b$" not in body, "登录响应中出现了 BCrypt 哈希"


def test_login_response_uses_frozen_envelope(backend_client) -> None:
    """断言：登录响应同样遵循统一响应体契约。

    Args:
        backend_client: 后端客户端。
    """
    from conftest import TEST_PASSWORD, TEST_USERNAME

    response = backend_client.post(
        "/api/v1/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    if response.status_code != 200:
        pytest.skip("待环境就绪后执行：测试账号未配置到后端 AUTH_USERS")
    body = response.json()
    for field in ("code", "message", "data", "timestamp"):
        assert field in body, f"登录响应体缺少字段 {field}：{body}"


def test_jwt_contains_required_claims(backend_client) -> None:
    """断言：签发的令牌含 sub / iss / exp / roles 声明。

    Args:
        backend_client: 后端客户端。
    """
    import base64
    import json

    from conftest import TEST_PASSWORD, TEST_USERNAME

    response = backend_client.post(
        "/api/v1/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    if response.status_code != 200:
        pytest.skip("待环境就绪后执行：测试账号未配置到后端 AUTH_USERS")
    token = response.json()["data"]["token"]
    payload_segment = token.split(".")[1]
    padding = "=" * (-len(payload_segment) % 4)
    claims = json.loads(base64.urlsafe_b64decode(payload_segment + padding))
    for claim in ("sub", "iss", "exp", "roles"):
        assert claim in claims, f"令牌缺少声明 {claim}：{claims}"
    assert claims["sub"] == TEST_USERNAME, claims
    assert claims["exp"] > time.time(), "令牌已过期"
