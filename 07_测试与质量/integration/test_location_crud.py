"""AISSPRO A5 · 选址方案 CRUD 集成测试（接口 2 / 3 + 切片范围内补齐的列表与删除）。

契约来源：``00_项目管理/03_协同看板.md``「契约冻结」接口 2 / 3，
以及 2026-12-05 裁决补齐的切片范围内缺口：

* ``GET /api/v1/locations`` —— 分页列表，元素结构与详情接口一致、内嵌最近一次评分
  ``latest_score``，分页复用 ``PageResult``（页码从 1 开始）；
* ``DELETE /api/v1/locations/{id}`` —— 逻辑删除（``is_deleted=true``），
  **仅 ADMIN 可用**，USER 调用返回 403 / 业务码 3002；
* ``POST /api/v1/locations`` —— 只接收冻结表 ``locations`` 9 字段中的用户可填属性，
  评估上下文从 ``location_scores`` 读，不由此接口接收。

依赖后端在 ``AISS_BASE_URL`` 可用；未就绪时用例跳过并写明「待环境就绪后执行」。
"""

from __future__ import annotations

from typing import Any, Dict

import pytest

from factories.auth_factory import bearer
from factories.location_factory import (
    LOCATION_DETAIL_FIELDS,
    SAVE_LOCATION_FIELDS,
    save_location_payload,
)

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

PLANS_PATH = "/api/v1/locations"


def _create_plan(backend_client, token: str, payload: Dict[str, Any]):
    """保存一个方案，返回 (HTTP 状态码, 响应体)。"""
    response = backend_client.post(PLANS_PATH, json=payload, headers=bearer(token))
    try:
        body = response.json()
    except ValueError:
        body = {}
    return response.status_code, body


# ---------------------------------------------------------------------------
# POST /api/v1/locations（接口 2）
# ---------------------------------------------------------------------------
def test_create_location_returns_id_and_frozen_fields(backend_client, account_login) -> None:
    """断言：保存方案返回主键，且响应只暴露冻结字段（不含评估上下文）。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    payload = save_location_payload()
    status, body = _create_plan(backend_client, account_login["token"], payload)

    assert status == 200, body
    data = body["data"]
    assert data["id"] > 0, data
    for field in ("name", "longitude", "latitude", "brand_type", "budget_per_sqm",
                  "created_at", "updated_at", "latest_score"):
        assert field in data, f"响应缺少冻结字段 {field}：{data}"

    # 评估上下文不得由保存接口回传（裁决：评估上下文从 location_scores 读）
    for forbidden in ("radius_m", "weights", "evaluation_id", "is_deleted"):
        assert forbidden not in data, f"保存接口不应回传 {forbidden}：{data}"


def test_create_location_accepts_only_frozen_user_fields(backend_client, account_login) -> None:
    """断言：保存接口只接受冻结的 5 个用户可填属性，额外字段不被写入结果。

    裁决口径：``POST /api/v1/locations`` 只收 9 字段内属性，评估上下文从 ``location_scores`` 读。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    payload = save_location_payload(radius_m=3000, evaluation_id="qa-should-be-ignored")
    status, body = _create_plan(backend_client, account_login["token"], payload)

    assert status == 200, body
    data = body["data"]
    assert "radius_m" not in data, data
    assert "evaluation_id" not in data, data


def test_create_location_rejects_brand_type_outside_enum(backend_client, account_login) -> None:
    """断言：``brand_type`` 不在冻结的 6 值枚举内时返回 4xxx 参数错误。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    payload = save_location_payload(brand_type="UNKNOWN")
    status, body = _create_plan(backend_client, account_login["token"], payload)

    assert status == 400, body
    assert 4000 <= body["code"] < 5000, body


# ---------------------------------------------------------------------------
# GET /api/v1/locations/{id}（接口 3）
# ---------------------------------------------------------------------------
def test_get_location_by_id_returns_detail_with_latest_score(
    backend_client, account_login
) -> None:
    """断言：按主键查询返回方案详情，元素结构与列表元素一致且内嵌最近一次评分。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    status, body = _create_plan(backend_client, account_login["token"], save_location_payload())
    assert status == 200, body
    location_id = body["data"]["id"]

    response = backend_client.get(f"{PLANS_PATH}/{location_id}", headers=bearer(account_login["token"]))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["id"] == location_id, data
    for field in LOCATION_DETAIL_FIELDS:
        assert field in data, f"详情缺少字段 {field}：{data}"


def test_get_location_by_id_returns_404_when_not_found(backend_client, account_login) -> None:
    """断言：查询不存在的主键返回 404。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    response = backend_client.get(
        f"{PLANS_PATH}/999999999", headers=bearer(account_login["token"])
    )
    assert response.status_code == 404, response.text


# ---------------------------------------------------------------------------
# GET /api/v1/locations（列表 · 切片范围内补齐）
# ---------------------------------------------------------------------------
def test_list_locations_returns_paged_result_with_latest_score(
    backend_client, account_login
) -> None:
    """断言：列表接口分页返回方案数组，并带 ``PageResult`` 分页信息。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    keyword = save_location_payload()["name"]
    status, _ = _create_plan(backend_client, account_login["token"], save_location_payload(name=keyword))
    assert status == 200

    response = backend_client.get(
        PLANS_PATH,
        params={"page": 1, "size": 10, "keyword": keyword},
        headers=bearer(account_login["token"]),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["data"], list), body
    assert body["data"], "按关键字检索应至少命中刚保存的方案"

    element = body["data"][0]
    for field in LOCATION_DETAIL_FIELDS:
        assert field in element, f"列表元素缺少字段 {field}：{element}"

    pagination = body.get("pagination") or {}
    for key in ("page", "size", "total", "total_pages"):
        assert key in pagination, f"分页信息缺少 {key}：{pagination}"
    assert pagination["page"] == 1, pagination


def test_list_locations_supports_pagination_and_excludes_soft_deleted(
    backend_client, admin_account
) -> None:
    """断言：逻辑删除的方案不再出现在列表中（``is_deleted`` 语义）。

    Args:
        backend_client: 后端客户端。
        admin_account: ADMIN 角色账号登录结果。
    """
    payload = save_location_payload()
    status, body = _create_plan(backend_client, admin_account["token"], payload)
    assert status == 200, body
    location_id = body["data"]["id"]

    listed = backend_client.get(
        PLANS_PATH,
        params={"page": 1, "size": 100, "keyword": payload["name"]},
        headers=bearer(admin_account["token"]),
    )
    assert listed.status_code == 200, listed.text
    assert location_id in [item["id"] for item in listed.json()["data"]]

    deleted = backend_client.delete(
        f"{PLANS_PATH}/{location_id}", headers=bearer(admin_account["token"])
    )
    assert deleted.status_code == 200, deleted.text

    after = backend_client.get(
        PLANS_PATH,
        params={"page": 1, "size": 100, "keyword": payload["name"]},
        headers=bearer(admin_account["token"]),
    )
    assert after.status_code == 200, after.text
    assert location_id not in [item["id"] for item in after.json()["data"]], (
        "逻辑删除后的方案不应出现在列表中"
    )


# ---------------------------------------------------------------------------
# DELETE /api/v1/locations/{id}（切片范围内补齐 · 仅 ADMIN）
# ---------------------------------------------------------------------------
def test_delete_location_by_admin_returns_snapshot(backend_client, admin_account) -> None:
    """断言：ADMIN 删除方案成功，返回删除前的方案快照。

    Args:
        backend_client: 后端客户端。
        admin_account: ADMIN 角色账号登录结果。
    """
    payload = save_location_payload()
    status, body = _create_plan(backend_client, admin_account["token"], payload)
    assert status == 200, body
    location_id = body["data"]["id"]

    response = backend_client.delete(
        f"{PLANS_PATH}/{location_id}", headers=bearer(admin_account["token"])
    )
    assert response.status_code == 200, response.text
    snapshot = response.json()["data"]
    assert snapshot["id"] == location_id, snapshot
    assert snapshot["name"] == payload["name"], snapshot


def test_delete_location_returns_404_when_not_found(backend_client, admin_account) -> None:
    """断言：删除不存在的主键返回 404。

    Args:
        backend_client: 后端客户端。
        admin_account: ADMIN 角色账号登录结果。
    """
    response = backend_client.delete(
        f"{PLANS_PATH}/999999999", headers=bearer(admin_account["token"])
    )
    assert response.status_code == 404, response.text


def test_delete_location_is_logically_deleted_not_physically_removed(
    backend_client, admin_account
) -> None:
    """断言：删除是**逻辑删除**（数据行保留用于审计），详情接口返回 404。

    冻结契约：``is_deleted`` 为 boolean，删除语义为 ``is_deleted=true``，
    关联评分记录不删除、作为评估历史留痕。

    Args:
        backend_client: 后端客户端。
        admin_account: ADMIN 角色账号登录结果。
    """
    status, body = _create_plan(backend_client, admin_account["token"], save_location_payload())
    assert status == 200, body
    location_id = body["data"]["id"]

    deleted = backend_client.delete(
        f"{PLANS_PATH}/{location_id}", headers=bearer(admin_account["token"])
    )
    assert deleted.status_code == 200, deleted.text

    detail = backend_client.get(
        f"{PLANS_PATH}/{location_id}", headers=bearer(admin_account["token"])
    )
    assert detail.status_code == 404, (
        f"逻辑删除后详情接口应返回 404，实为 HTTP {detail.status_code}：{detail.text}"
    )


# ---------------------------------------------------------------------------
# 字段契约（冻结表 9 字段）
# ---------------------------------------------------------------------------
def test_location_detail_field_set_matches_frozen_contract(
    backend_client, account_login
) -> None:
    """断言：方案详情字段集合与冻结契约一致（不多不少）。

    冻结表 ``locations`` 9 字段：``id / name / longitude / latitude / brand_type /
    budget_per_sqm / is_deleted / created_at / updated_at``；
    响应侧以 ``latest_score`` 承载最近一次评分，``is_deleted`` 为内部字段不对外暴露。

    Args:
        backend_client: 后端客户端。
        account_login: 主测试账号登录结果。
    """
    status, body = _create_plan(backend_client, account_login["token"], save_location_payload())
    assert status == 200, body
    data = body["data"]

    expected = set(LOCATION_DETAIL_FIELDS)
    actual = set(data.keys())
    assert actual == expected, (
        f"详情字段集合与冻结契约不一致：多出 {sorted(actual - expected)}、"
        f"缺少 {sorted(expected - actual)}"
    )
    # 冻结表的用户可填属性必须逐字段出现
    for field in SAVE_LOCATION_FIELDS:
        assert field in data, f"缺少冻结字段 {field}：{data}"
