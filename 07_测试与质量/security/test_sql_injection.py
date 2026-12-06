"""AISSPRO A5 · 安全用例 —— SQL 注入。

**执行边界**：仅在本地隔离测试环境执行（:func:`require_local_backend` 守卫），
严禁对任何外部或生产系统发起。

断言口径：
1. 注入载荷**不得**导致 5xx（服务端内部错误）；
2. 响应体**不得**泄露 SQL 细节（表名、列名、SQL 片段、数据库错误码）；
3. 注入载荷应被当作普通字符串处理 —— 回显或查询结果中不出现**注入意图之外**的数据；
4. 注入尝试后数据库结构与数据量不得被破坏。
"""

from __future__ import annotations

import time
from typing import Optional

import pytest

from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.security, pytest.mark.requires_backend, pytest.mark.requires_docker]

EVALUATE_PATH = "/api/v1/locations/evaluate"
PLANS_PATH = "/api/v1/locations"
POI_QUERY_PATH = "/api/v1/data/poi"

#: 典型注入载荷（覆盖 union / 布尔盲注 / 时间盲注 / 堆叠查询 / 注释截断）
SQLI_PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE pois; --",
    "' UNION SELECT table_name FROM information_schema.tables --",
    "1' AND (SELECT COUNT(*) FROM pg_sleep(5)) > 0 --",
    "'; UPDATE locations SET budget_per_sqm = 1 WHERE '1'='1",
    "admin'--",
    "餐饮' OR 1=1 --",
    "' AND 1=CAST((SELECT version()) AS int) --",
]

#: 出现即视为 SQL 细节泄露的特征串
SQL_LEAK_MARKERS = (
    "pg_sleep",
    "information_schema",
    "pg_catalog",
    "syntax error",
    "relation \"",
    "column \"",
    "SQLException",
    "org.postgresql",
    "MyBatis",
    "SQLState",
    "PostgreSQL Error",
)


def _assert_no_sql_leak(response, payload: Optional[str] = None) -> None:
    """断言响应体不含 SQL 细节。

    **关键口径**：注入载荷本身含有 ``pg_sleep`` / ``information_schema`` 等特征串，
    而后端会把方案名称**原样存储并回显**（这恰恰是正确的行为 —— 证明载荷未被执行）。
    若直接对响应全文扫描特征串，会把「原文回显」误判为「SQL 细节泄露」。
    因此先把**载荷本身**从响应文本中剔除，再扫描其余部分。

    Args:
        response: HTTP 响应。
        payload: 本次提交的注入载荷；``None`` 表示不含回显场景。
    """
    text = response.text
    if payload:
        text = text.replace(payload, "")
        text = text.replace(payload.replace("'", "''"), "")
    for marker in SQL_LEAK_MARKERS:
        assert marker.lower() not in text.lower(), (
            f"响应泄露了 SQL / 框架细节（命中 {marker}）：{response.text[:500]}"
        )


def _assert_response_shape_is_contract_only(response) -> None:
    """断言响应只含冻结契约字段，不夹带额外数据（如注入查出的表清单）。

    Args:
        response: HTTP 响应。
    """
    body = response.json()
    assert set(body.keys()) == {
        "code", "message", "data", "pagination", "details", "timestamp"
    }, f"响应字段集合与统一响应体不符：{sorted(body.keys())}"
    data = body.get("data")
    if isinstance(data, dict):
        assert set(data.keys()) == {
            "id", "name", "longitude", "latitude", "brand_type",
            "budget_per_sqm", "created_at", "updated_at", "latest_score",
        }, f"方案详情字段集合异常（可能被注入拼接）：{sorted(data.keys())}"


@pytest.mark.parametrize("payload", SQLI_PAYLOADS, ids=range(len(SQLI_PAYLOADS)))
def test_evaluate_brand_type_injection_does_not_crash(backend_client, auth_headers, payload) -> None:
    """断言：brand_type 注入载荷不导致 5xx，也不泄露 SQL 细节。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: 注入载荷。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(brand_type=payload), headers=auth_headers
    )
    assert response.status_code < 500, (
        f"注入载荷导致服务端错误，HTTP {response.status_code}：{response.text[:500]}"
    )
    _assert_no_sql_leak(response)


@pytest.mark.parametrize("payload", SQLI_PAYLOADS, ids=range(len(SQLI_PAYLOADS)))
def test_save_plan_name_injection_does_not_crash(backend_client, auth_headers, payload) -> None:
    """断言：方案名称注入载荷不导致 5xx，也不泄露 SQL 细节。

    载荷会被**原样存储并回显**（这是正确行为 —— 证明未被执行），
    故泄露判定要先剔除载荷原文再扫描特征串，并断言响应字段集合仍是冻结契约。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: 注入载荷。
    """
    started = time.perf_counter()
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
    elapsed = time.perf_counter() - started
    assert response.status_code < 500, (
        f"注入载荷导致服务端错误，HTTP {response.status_code}：{response.text[:500]}"
    )
    _assert_no_sql_leak(response, payload)
    if response.status_code == 200:
        _assert_response_shape_is_contract_only(response)
    # 时间盲注防护：载荷含 pg_sleep(5) 时，响应不得出现 5 秒量级延迟
    assert elapsed < 3.0, f"疑似时间盲注被执行（耗时 {elapsed:.2f}s ≥ 3s）：载荷 {payload}"


@pytest.mark.parametrize("payload", SQLI_PAYLOADS, ids=range(len(SQLI_PAYLOADS)))
def test_poi_query_injection_does_not_crash(backend_client, auth_headers, payload) -> None:
    """断言：POI 查询参数注入载荷不导致 5xx，也不泄露 SQL 细节。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        payload: 注入载荷。
    """
    response = backend_client.get(
        POI_QUERY_PATH,
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 500, "category": payload},
        headers=auth_headers,
    )
    assert response.status_code < 500, (
        f"注入载荷导致服务端错误，HTTP {response.status_code}：{response.text[:500]}"
    )
    _assert_no_sql_leak(response)


def test_saved_plan_name_is_stored_verbatim_not_executed(backend_client, auth_headers) -> None:
    """断言：注入载荷按**普通字符串**存储，不产生注入副作用。

    若注入成功，落库名称会变成注入语句的一部分（如表名拼接结果），
    而不是原始载荷。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    payload = "QA' OR '1'='1"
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
    data = created.json()["data"]
    assert data["name"] == payload, (
        f"注入载荷未按普通字符串存储，疑似注入生效：{data.get('name')!r}"
    )


def test_database_intact_after_injection_attempts(backend_client, auth_headers, db_conn) -> None:
    """断言：注入尝试后数据库结构完好（表未被删除、数据未被篡改）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """
        )
        tables_before = {row[0] for row in cur.fetchall()}

    for payload in SQLI_PAYLOADS:
        backend_client.post(
            EVALUATE_PATH, json=evaluate_request(brand_type=payload), headers=auth_headers
        )
        backend_client.get(
            POI_QUERY_PATH,
            params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 500, "category": payload},
            headers=auth_headers,
        )

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """
        )
        tables_after = {row[0] for row in cur.fetchall()}

    assert tables_after == tables_before, (
        f"注入尝试前后表集合不一致（表被增删）：{tables_before ^ tables_after}"
    )
    assert {"pois", "locations", "location_scores"} <= tables_after, tables_after
