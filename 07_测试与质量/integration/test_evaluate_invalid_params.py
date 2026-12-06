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


def test_numeric_string_parameters_are_parsed_without_error(backend_client, auth_headers) -> None:
    """断言：数字字段传**数字字符串**时不产生 5xx，且与整数形态结果一致。

    **契约严格性待澄清项（缺陷 D-008）**：实测后端按 Jackson 默认的宽松强制
    把 ``radius_m="500"`` 解析为 500 并返回 200（非 4xxx）；
    而 ``longitude="abc"`` 这类**非数字**字符串会被正确拒绝为 400 / 4001。

    冻结契约只声明了字段类型，**未声明**「类型不匹配必须 4xxx」，
    因此本用例断言的是**安全且确定**的性质（不 5xx、结果一致），
    并把「是否要求严格类型」作为契约澄清项上报 Chief（见 ``docs/defect-log.md`` D-008）。
    若 Chief 裁决要求严格类型，本用例需改为断言 4xxx。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    numeric_string = backend_client.post(
        EVALUATE_PATH,
        json=evaluate_request(radius_m="500"),
        headers=auth_headers,
    )
    integer_form = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(radius_m=500), headers=auth_headers
    )
    assert numeric_string.status_code < 500, (
        f"数字字符串形态不得触发服务端错误，HTTP {numeric_string.status_code}："
        f"{numeric_string.text[:300]}"
    )
    assert numeric_string.status_code == integer_form.status_code, (
        f"数字字符串与整数形态的状态码不一致："
        f"{numeric_string.status_code} vs {integer_form.status_code}"
    )
    if numeric_string.status_code == 200:
        assert (
            numeric_string.json()["data"]["candidates"]
            == integer_form.json()["data"]["candidates"]
        ), "数字字符串与整数形态的候选点位不一致（解析行为有差异）"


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
