"""AISSPRO A5 · 集成测试 —— 接口 1 鉴权与越权（错误码 3xxx 段）。

契约来源：看板「错误码：… 3xxx 权限」+ 开发规范 7.2「所有接口必须鉴权（JWT）」。

覆盖：
* 3001 未认证 / 凭证失效；
* 3002 已认证但越权访问他人资源；
* 未携带令牌的请求不得返回 200。

越权（3002）依赖方案保存接口（US-025）与第二个测试账号，
未具备条件时跳过并说明「待环境就绪后执行」。
"""

from __future__ import annotations

import json
import os

import pytest

from factories.auth_factory import INVALID_TOKENS, bearer
from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"

#: 第二个测试账号（用于跨用户越权断言）
SECOND_USERNAME = os.environ.get("AISS_TEST_USER_2", "qa_tester_b")
SECOND_PASSWORD = os.environ.get("AISS_TEST_PASSWORD_2", "Qa@Test2026b")


def test_evaluate_without_token_returns_3001(backend_client) -> None:
    """断言：未携带令牌返回 HTTP 401 且业务码 3001。

    Args:
        backend_client: 后端客户端。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request())
    assert response.status_code == 401, f"HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert body["code"] == 3001, f"错误码应为 3001：{body}"
    assert body["data"] is None


@pytest.mark.parametrize(
    "token_name, token",
    [(name, value) for name, value in INVALID_TOKENS.items() if name != "missing"],
    ids=[name for name in INVALID_TOKENS if name != "missing"],
)
def test_evaluate_with_invalid_token_returns_3001(backend_client, token_name: str, token) -> None:
    """断言：非法令牌（格式错误 / 过期 / 签名不符 / alg=none / 载荷篡改）一律 3001。

    Args:
        backend_client: 后端客户端。
        token_name: 令牌场景名。
        token: 令牌值。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=bearer(token))
    assert response.status_code == 401, f"[{token_name}] HTTP {response.status_code}: {response.text}"
    assert response.json()["code"] == 3001, f"[{token_name}] 错误码应为 3001：{response.text}"


def test_evaluate_with_empty_bearer_returns_3001(backend_client) -> None:
    """断言：空 Bearer 令牌返回 3001。

    ``"Bearer "`` 带尾随空格会被 httpx **客户端侧**拒绝（``LocalProtocolError``），
    请求根本到不了服务端；故用裸 socket 原样发出，测服务端对空令牌的真实行为。

    Args:
        backend_client: 后端客户端。
    """
    from factories.auth_factory import raw_request_with_authorization_header
    from qa_env import BACKEND_URL

    status, body = raw_request_with_authorization_header(
        BACKEND_URL, EVALUATE_PATH, "Bearer ", method="POST", json_body=evaluate_request()
    )
    assert status == 401, body
    assert json.loads(body)["code"] == 3001, body


def test_evaluate_with_malformed_authorization_header_returns_3001(backend_client) -> None:
    """断言：Authorization 头格式非法（非 Bearer 方案）返回 3001。

    Args:
        backend_client: 后端客户端。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers={"Authorization": "Basic abc123"}
    )
    assert response.status_code == 401, response.text
    assert response.json()["code"] == 3001, response.text


def test_login_with_wrong_password_returns_3001(backend_client) -> None:
    """断言：口令错误返回 3001，且提示不泄露账号是否存在（防账号枚举）。

    Args:
        backend_client: 后端客户端。
    """
    wrong_password = backend_client.post(
        "/api/v1/auth/login", json={"username": "qa_tester", "password": "wrong-password"}
    )
    unknown_user = backend_client.post(
        "/api/v1/auth/login", json={"username": "no_such_user_at_all", "password": "wrong-password"}
    )
    assert wrong_password.status_code == 401, wrong_password.text
    assert unknown_user.status_code == 401, unknown_user.text
    assert wrong_password.json()["message"] == unknown_user.json()["message"], (
        "账号不存在与口令错误的提示不一致，存在账号枚举风险"
    )


def test_evaluate_with_valid_token_is_authorized(backend_client, auth_headers) -> None:
    """断言：合法令牌可以通过鉴权（与 3001 用例形成对照）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
    assert response.status_code != 401, f"合法令牌被拒：{response.text}"


@pytest.mark.xfail(
    strict=True,
    reason=(
        "缺陷 D-003（**契约面缺口**，已裁决本期不交付）：2026-12-05 产品负责人裁决采用方案 B"
        "（JWT 角色声明 + @PreAuthorize），其中明确「**资源级归属本期不交付**」——"
        "冻结的 locations 表 9 个字段中无归属人字段，无法判定「他人资源」，"
        "故「用户 B 读取用户 A 的方案」在当前表结构下不可实现，"
        "实测后端返回 HTTP 200（详情接口对 ADMIN 与 USER 同样开放）。"
        "落地该项须给 locations 增加归属人字段，并走正式契约变更申请、与甲方规格对齐。"
        "角色型 3002 已由 security/test_access_control.py::"
        "test_user_role_calling_admin_only_operation_returns_3002 覆盖。"
        "缺口关闭后本用例转为 XPASS 并需移除标记。"
    ),
)
def test_cross_user_plan_access_returns_3002(backend_client, auth_headers) -> None:
    """断言：用户 B 访问用户 A 的方案返回 3002（越权）。

    依赖方案保存接口与第二个测试账号。

    Args:
        backend_client: 后端客户端。
        auth_headers: 用户 A 的鉴权头。
    """
    second_login = backend_client.post(
        "/api/v1/auth/login", json={"username": SECOND_USERNAME, "password": SECOND_PASSWORD}
    )
    if second_login.status_code != 200:
        pytest.skip(
            f"待环境就绪后执行：第二个测试账号不可用（HTTP {second_login.status_code}）"
        )
    second_headers = bearer(second_login.json()["data"]["token"])

    created = backend_client.post(
        PLANS_PATH,
        json={
            "name": "QA-越权用例方案",
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    if created.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {created.status_code}）")
    plan_id = created.json()["data"]["id"]

    response = backend_client.get(f"{PLANS_PATH}/{plan_id}", headers=second_headers)
    assert response.status_code == 403, (
        f"跨用户访问应返回 403，实为 HTTP {response.status_code}：{response.text}"
    )
    assert response.json()["code"] == 3002, f"错误码应为 3002：{response.text}"
