"""AISSPRO A5 · 集成测试 —— 接口 1 参数非法（错误码 4xxx 段）。

契约来源：看板「错误码：1xxx 系统 / 2xxx 业务 / 3xxx 权限 / 4xxx 参数 / 5xxx API」。

断言要点：参数非法时 HTTP 为 4xx，业务错误码落在 4xxx 段，
且响应体仍是冻结的统一响应体结构（不是 Spring 默认错误页）。
"""

from __future__ import annotations

import pytest

from factories.evaluate_factory import evaluate_request, invalid_evaluate_requests

pytestmark = [pytest.mark.integration, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"

#: 允许的参数错误 HTTP 状态码
CLIENT_ERROR_STATUSES = {400, 422}


@pytest.mark.parametrize("payload", invalid_evaluate_requests())
def test_evaluate_invalid_params_returns_4xxx(backend_client, auth_headers, payload) -> None:
    """断言：参数非法返回 4xx 且业务错误码落在 4xxx 段。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: 非法请求体。
    """
    response = backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)
    assert response.status_code in CLIENT_ERROR_STATUSES, (
        f"参数非法应返回 4xx，实为 HTTP {response.status_code}：{response.text}"
    )
    body = response.json()
    assert 4000 <= body["code"] < 5000, f"错误码应在 4xxx 段：{body}"
    assert body.get("message"), f"缺少错误描述：{body}"


@pytest.mark.parametrize("payload", invalid_evaluate_requests())
def test_evaluate_invalid_params_returns_frozen_envelope(backend_client, auth_headers, payload) -> None:
    """断言：参数非法时仍返回冻结的统一响应体（含 code / message / data / timestamp）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: 非法请求体。
    """
    response = backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)
    body = response.json()
    for field in ("code", "message", "data", "timestamp"):
        assert field in body, f"错误响应体缺少字段 {field}：{body}"
    assert body["data"] is None, "失败响应的 data 应为 null"


@pytest.mark.parametrize(
    "field,value",
    [
        ("radius_m", "500"),
        ("longitude", "121.4737"),
        ("budget_per_sqm", "800"),
    ],
)
def test_numeric_string_parameters_are_rejected_with_4001(
    backend_client, auth_headers, field: str, value: str
) -> None:
    """断言：标量字段传**数字字符串**时统一返回 **400 / 4001**（缺陷 D-008 闭环口径）。

    **口径变更留痕**：本用例原名 ``test_numeric_string_parameters_are_parsed_without_error``，
    断言的是「数字字符串被宽松解析为数字且不报错」。那是 **D-008 落地前**的实测行为 ——
    @Backend ``1f04003`` 关闭 Jackson 标量强制转换后（``CoercionInputShape.String`` → ``Fail``），
    该行为已**不复存在**，故按台账登记的「待收紧项」改为严格断言。

    同时保留**正向对照**：同一字段用数值类型提交必须 200（防止把正常请求一并拦掉）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        field: 被改成字符串形态的字段名。
        value: 字符串形态的值。
    """
    payload = evaluate_request(**{field: value})
    response = backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)

    assert response.status_code == 400, (
        f"{field} 传数字字符串应返回 HTTP 400，实为 {response.status_code}：{response.text[:300]}"
    )
    body = response.json()
    assert body["code"] == 4001, f"业务码应为 4001，实为 {body.get('code')}：{body}"
    assert body.get("data") is None, f"失败响应的 data 应为 null：{body}"

    # 正向对照：数值类型必须仍然可用（防误伤）
    ok = backend_client.post(EVALUATE_PATH, json=evaluate_request(), headers=auth_headers)
    assert ok.status_code == 200, (
        f"数值类型请求被误伤，HTTP {ok.status_code}：{ok.text[:300]}"
    )


def test_evaluate_malformed_json_returns_4xxx(backend_client, auth_headers) -> None:
    """断言：请求体不是合法 JSON 时返回 4xxx（不得 500）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(
        EVALUATE_PATH,
        content=b"{not-json",
        headers={**auth_headers, "Content-Type": "application/json"},
    )
    assert response.status_code in CLIENT_ERROR_STATUSES, (
        f"JSON 解析失败应返回 4xx，实为 HTTP {response.status_code}：{response.text}"
    )
    assert 4000 <= response.json()["code"] < 5000, response.text


def test_evaluate_empty_body_returns_4xxx(backend_client, auth_headers) -> None:
    """断言：空请求体返回 4xxx。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(EVALUATE_PATH, json={}, headers=auth_headers)
    assert response.status_code in CLIENT_ERROR_STATUSES, (
        f"空请求体应返回 4xx，实为 HTTP {response.status_code}：{response.text}"
    )
    assert 4000 <= response.json()["code"] < 5000, response.text


def test_evaluate_unknown_field_is_tolerated_or_rejected_with_4xxx(backend_client, auth_headers) -> None:
    """断言：契约外字段不得被静默接受并产生错误行为。

    允许两种合法结果：拒绝并返回 4xxx，或显式忽略（返回 200）；
    但不得返回 5xx（说明服务端在处理未知字段时崩溃）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    payload = evaluate_request()
    payload["unexpected_field"] = "should_not_break"
    response = backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)
    assert response.status_code < 500, (
        f"未知字段导致服务端错误，HTTP {response.status_code}：{response.text}"
    )
    if response.status_code != 200:
        assert 4000 <= response.json()["code"] < 5000, response.text


@pytest.mark.parametrize(
    "radius_m",
    [100, 500, 1000, 3000],
    ids=["100m", "500m", "1km", "3km"],
)
def test_evaluate_valid_radius_values_are_accepted(backend_client, auth_headers, radius_m: int) -> None:
    """断言：业务约定的合法半径取值被接受（不误报参数错误）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        radius_m: 半径（米）。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(radius_m=radius_m), headers=auth_headers
    )
    assert response.status_code != 400, (
        f"合法半径 {radius_m}m 被判为参数错误：{response.text}"
    )
