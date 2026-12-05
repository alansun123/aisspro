"""AISSPRO A5 · 安全用例 —— 越权访问（错误码 3002 段）。

看板错误码分段含「3xxx 权限」，其中：
* 3001 未认证或凭证失效；
* 3002 已认证但无权访问该资源。

**当前实现的结构性约束（需 Chief 裁决，见缺陷 D-003）**：
冻结的 ``locations`` 表 9 个字段中**没有归属人字段**，且 ``SecurityConfig``
只要求「已认证」，未配置任何基于角色或归属的授权规则。因此「资源级越权」
（用户 B 读取用户 A 的方案）在当前表结构下**不可实现**。
本文件对可达的 3001 / 3003 做实测断言，对不可达的 3002 以 xfail 记录该缺口。

所有攻击性验证仅在本地回环环境执行（见 :func:`require_local_backend`）。
"""

from __future__ import annotations

import pytest

from factories.auth_factory import bearer
from factories.evaluate_factory import evaluate_request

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

    Args:
        backend_client: 后端客户端。
        require_local_backend: 本地环境守卫。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(), headers={"Authorization": "Bearer    "}
    )
    assert response.status_code == 401, response.text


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
        "缺陷 D-003（契约缺口，需 Chief 裁决）：冻结的 locations 表 9 个字段中无归属人字段，"
        "SecurityConfig 亦无基于角色/归属的授权规则，资源级越权（3002）在当前表结构下不可实现。"
        "需决策：①在 locations 增加 owner 字段（变更冻结契约）；"
        "②或引入角色化接口（ADMIN/USER）并用 @PreAuthorize 守卫；"
        "③或明确本迭代不交付资源级越权控制并记录风险。"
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

    from conftest import TEST_PASSWORD, TEST_USERNAME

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
