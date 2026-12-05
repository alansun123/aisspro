"""AISSPRO A5 · 安全用例 —— 越权访问（错误码 3002 段）。

看板错误码分段含「3xxx 权限」，其中：
* 3001 未认证或凭证失效；
* 3002 已认证但无权访问该资源。

**D-003 裁决（2026-12-05，产品负责人）**：采用**方案 B** —— JWT 角色声明
（``ADMIN`` / ``USER``）+ ``@PreAuthorize`` 守卫；不新增角色表、不改冻结表结构，
越权统一抛 ``ErrorCode.FORBIDDEN(3002)``，不新增错误码。

据此本文件分两类断言：

1. **角色型 3002**（可实现，已落地）：USER 调用 ADMIN-only 操作
   （``DELETE /api/v1/locations/{id}``）→ HTTP 403 / 业务码 3002；
   并以 ADMIN 调用同一操作作**正向对照**，证明 3002 来自角色判定而非一刀切拒绝；
2. **资源级 3002**（契约面缺口，本期不交付）：``locations`` 表无归属人字段，
   「用户 B 访问用户 A 的方案」在当前表结构下不可实现，按裁决保留为 xfail 并在
   台账中登记为契约面缺口。

所有攻击性验证仅在本地回环环境执行（见 :func:`require_local_backend`）。
"""

from __future__ import annotations

import pytest

from factories.auth_factory import bearer
from factories.evaluate_factory import evaluate_request
from factories.location_factory import save_location_payload

pytestmark = [pytest.mark.security, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"


def test_unauthenticated_request_is_3001(backend_client, require_local_backend) -> None:
    """断言：未认证请求返回 3001（可达的权限错误）。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    response = backend_client.post(EVALUATE_PATH, json=evaluate_request())
    assert response.status_code == 401, response.text
    assert response.json()["code"] == 3001, response.text


def test_authorization_header_cannot_be_bypassed_with_empty_value(backend_client, require_local_backend) -> None:
    """断言：空 Authorization 头不能绕过鉴权。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers={"Authorization": ""}
    )
    assert response.status_code == 401, response.text
    assert response.json()["code"] == 3001, response.text


def test_authorization_cannot_be_bypassed_with_whitespace_token(backend_client, require_local_backend) -> None:
    """断言：仅含空格的令牌不能绕过鉴权。

    ``"Bearer    "`` 带尾随空白会被 httpx **客户端侧**拒绝（请求到不了服务端），
    故用裸 socket 原样发出，测服务端对畸形鉴权头的真实行为。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    import json

    from factories.auth_factory import raw_request_with_authorization_header
    from qa_env import BACKEND_URL

    status, body = raw_request_with_authorization_header(
        BACKEND_URL, EVALUATE_PATH, "Bearer    ", method="POST", json_body=evaluate_request()
    )
    assert status == 401, body
    assert json.loads(body)["code"] == 3001, body


def test_plan_list_requires_authentication(backend_client, require_local_backend) -> None:
    """断言：方案列表接口同样受鉴权保护。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    response = backend_client.get(PLANS_PATH)
    assert response.status_code == 401, (
        f"方案列表未受鉴权保护，HTTP {response.status_code}：{response.text}"
    )
    assert response.json()["code"] == 3001, response.text


def test_poi_query_requires_authentication(backend_client, require_local_backend) -> None:
    """断言：POI 查询接口受鉴权保护。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    response = backend_client.get(
        "/api/v1/data/poi",
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 500},
    )
    assert response.status_code == 401, (
        f"POI 查询未受鉴权保护，HTTP {response.status_code}：{response.text}"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "缺陷 D-003（**契约面缺口**，已裁决本期不交付）：2026-12-05 产品负责人裁决采用方案 B"
        "（JWT 角色声明 + @PreAuthorize），其中明确「**资源级归属本期不交付**」——"
        "冻结的 locations 表 9 个字段中无归属人字段，无法判定「他人资源」，"
        "故「用户 B 读取用户 A 的方案」在当前表结构下不可实现。"
        "落地该项须给 locations 增加归属人字段，并走正式契约变更申请、与甲方规格对齐。"
        "角色型 3002 已由 test_user_role_calling_admin_only_operation_returns_3002 覆盖。"
        "缺口关闭后本用例转为 XPASS 并需移除标记。"
    ),
)
def test_cross_user_resource_access_returns_3002(backend_client, require_local_backend) -> None:
    """断言：用户 B 访问用户 A 的方案返回 3002（越权）。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    import os

    from qa_env import TEST_PASSWORD, TEST_USERNAME

    owner = backend_client.post(
        "/api/v1/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    if owner.status_code != 200:
        pytest.skip("待环境就绪后执行：测试账号未配置到后端 AUTH_USERS")
    other_username = os.environ.get("AISS_TEST_USER_2", "qa_tester_b")
    other_password = os.environ.get("AISS_TEST_PASSWORD_2", "Qa@Test2026b")
    other = backend_client.post(
        "/api/v1/auth/login", json={"username": other_username, "password": other_password}
    )
    if other.status_code != 200:
        pytest.skip("待环境就绪后执行：第二个测试账号不可用")

    created = backend_client.post(
        PLANS_PATH,
        json={
            "name": "QA-越权用例方案",
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=bearer(owner.json()["data"]["token"]),
    )
    if created.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {created.status_code}）")
    plan_id = created.json()["data"]["id"]

    response = backend_client.get(
        f"{PLANS_PATH}/{plan_id}", headers=bearer(other.json()["data"]["token"])
    )
    assert response.status_code == 403, (
        f"跨用户访问应返回 403，实为 HTTP {response.status_code}：{response.text}"
    )
    assert response.json()["code"] == 3002, response.text


# ---------------------------------------------------------------------------
# 角色型 3002（D-003 裁决方案 B：JWT roles 声明 + @PreAuthorize）
# ---------------------------------------------------------------------------
def test_login_response_declares_roles_claim(account_login) -> None:
    """断言：登录响应下发 ``roles`` 角色声明（方案 B 的前提）。

    Args:
        account_login: 主测试账号登录结果。
    """
    assert account_login["roles"], "登录响应未下发 roles 声明（D-003 方案 B 未生效）"
    for role in account_login["roles"]:
        assert role in ("ADMIN", "USER"), f"未知角色取值：{account_login['roles']}"


def test_user_role_calling_admin_only_operation_returns_3002(
    backend_client, require_local_backend, user_account
) -> None:
    """断言：USER 调用 ADMIN-only 操作返回 3002（角色型越权）。

    D-003 裁决方案 B 落地细则⑤：USER 调用 ADMIN-only 操作 → 3002。
    当前 ADMIN-only 操作为 ``DELETE /api/v1/locations/{id}``。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
        user_account: USER 角色账号登录结果。
    """
    assert "USER" in user_account["roles"], user_account["roles"]

    created = backend_client.post(
        PLANS_PATH,
        json=save_location_payload(name="QA-角色越权用例方案"),
        headers=bearer(user_account["token"]),
    )
    if created.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {created.status_code}）")
    plan_id = created.json()["data"]["id"]

    response = backend_client.delete(
        f"{PLANS_PATH}/{plan_id}", headers=bearer(user_account["token"])
    )
    assert response.status_code == 403, (
        f"USER 调用 ADMIN-only 操作应返回 403，实为 HTTP {response.status_code}：{response.text}"
    )
    body = response.json()
    assert body["code"] == 3002, body


def test_admin_role_calling_admin_only_operation_is_allowed(
    backend_client, require_local_backend, admin_account
) -> None:
    """断言：ADMIN 调用同一 ADMIN-only 操作成功（正向对照）。

    没有这条对照就无法区分「3002 来自角色判定」与「该接口对所有角色都拒绝」。

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
        admin_account: ADMIN 角色账号登录结果。
    """
    assert "ADMIN" in admin_account["roles"], admin_account["roles"]

    created = backend_client.post(
        PLANS_PATH,
        json=save_location_payload(name="QA-角色正向对照方案"),
        headers=bearer(admin_account["token"]),
    )
    if created.status_code != 200:
        pytest.skip(f"待环境就绪后执行：方案保存接口不可用（HTTP {created.status_code}）")
    plan_id = created.json()["data"]["id"]

    response = backend_client.delete(
        f"{PLANS_PATH}/{plan_id}", headers=bearer(admin_account["token"])
    )
    assert response.status_code == 200, (
        f"ADMIN 调用 ADMIN-only 操作应成功，实为 HTTP {response.status_code}：{response.text}"
    )
