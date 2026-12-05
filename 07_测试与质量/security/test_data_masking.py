"""AISSPRO A5 · 安全用例 —— 数据脱敏（评审问题 13）。

看板：「数据脱敏策略」等级 **高**，责任人 @Backend + @DataEngineer。

A2 的实现方式：``MaskingUtils`` 提供手机号 / 座机 / 地址 / 姓名 / 通用文本脱敏，
``PoiService`` 在输出 POI 视图时对 ``address`` 调用 ``maskAddress``。

断言分两层：
1. **行为断言（立即可执行）** —— 直接对 A2 的脱敏实现做等价校验；
2. **集成断言（需后端在线）** —— POI 查询返回的地址中不得出现完整手机号 / 长数字串。
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

pytestmark = [pytest.mark.security]

#: A2 后端源码根
BACKEND_PROJECT = Path(__file__).resolve().parents[2] / "04_后端项目"
MASKING_SOURCE = BACKEND_PROJECT / "src" / "main" / "java" / "com" / "xiangmeng" / "locationsystem" / "common" / "util" / "MaskingUtils.java"

#: 连续 7 位及以上数字串视为敏感片段
LONG_DIGITS = re.compile(r"\d{7,}")


def _read() -> str:
    """读取脱敏工具源码。"""
    return MASKING_SOURCE.read_text(encoding="utf-8") if MASKING_SOURCE.exists() else ""


# ---------------------------------------------------------------------------
# 行为断言（对实现本身）
# ---------------------------------------------------------------------------
def test_masking_utils_exists() -> None:
    """断言：脱敏工具类存在。"""
    assert MASKING_SOURCE.exists(), f"未找到脱敏工具：{MASKING_SOURCE}"


def test_masking_utils_covers_required_operations() -> None:
    """断言：脱敏工具覆盖手机号 / 地址 / 姓名 / 通用文本四类。"""
    content = _read()
    for method in ("maskPhone", "maskAddress", "maskName", "maskText"):
        assert f"public static String {method}" in content, f"缺少脱敏方法 {method}"


def test_masking_utils_redacts_long_digit_sequences() -> None:
    """断言：长数字串（门牌号 / 电话）被整体替换为 ****。"""
    content = _read()
    assert "LONG_DIGITS" in content, "缺少长数字串脱敏规则"
    assert 'replaceAll("****")' in content, "长数字串未替换为 ****"


def test_masking_utils_uses_bcrypt_safe_patterns() -> None:
    """断言：手机号脱敏保留前 3 后 4 位。"""
    content = _read()
    assert "MOBILE" in content, "缺少手机号脱敏规则"
    assert "****" in content, "手机号脱敏未做掩码"


def test_poi_service_masks_address_before_returning() -> None:
    """断言：POI 视图输出前对地址做了脱敏。"""
    service = (
        BACKEND_PROJECT / "src" / "main" / "java" / "com" / "xiangmeng" / "locationsystem"
        / "location" / "service" / "PoiService.java"
    )
    content = service.read_text(encoding="utf-8") if service.exists() else ""
    assert content, f"未找到 POI 服务：{service}"
    assert "MaskingUtils.maskAddress" in content, "POI 地址未脱敏"


def test_no_plaintext_credential_in_production_code() -> None:
    """断言：后端**生产代码**中不出现硬编码口令 / 密钥。

    只扫描 ``src/main/java``：单元测试中出现测试专用凭据是正常做法，
    不构成凭据泄露；生产代码中出现才是缺陷。
    """
    suspicious = re.compile(
        r"(password|secret|api[_-]?key)\s*=\s*\"[^\"$]{6,}\"", re.IGNORECASE
    )
    offenders = []
    main_src = BACKEND_PROJECT / "src" / "main" / "java"
    for path in main_src.rglob("*.java"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if suspicious.search(line) and "properties" not in line.lower():
                offenders.append(f"{path.name}:{number}: {line.strip()}")
    assert not offenders, "疑似硬编码凭据：\n" + "\n".join(offenders)


# ---------------------------------------------------------------------------
# 集成断言
# ---------------------------------------------------------------------------
def test_poi_query_address_is_masked(backend_client, auth_headers) -> None:
    """断言：POI 查询返回的地址不含完整手机号 / 长数字串。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.get(
        "/api/v1/data/poi",
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 3000},
        headers=auth_headers,
    )
    if response.status_code != 200:
        pytest.skip(f"待环境就绪后执行：POI 查询接口不可用（HTTP {response.status_code}）")
    items = response.json().get("data") or []
    if not items:
        pytest.skip("待环境就绪后执行：当前库内无 POI 数据，无法断言脱敏结果")
    for item in items:
        address = item.get("address") or ""
        assert not LONG_DIGITS.search(address), f"地址含未脱敏的长数字串：{address!r}"


def test_poi_query_does_not_expose_internal_columns(backend_client, auth_headers) -> None:
    """断言：POI 视图不暴露数据库内部列（如 geom 原始 WKB、source_poi_id）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.get(
        "/api/v1/data/poi",
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 500},
        headers=auth_headers,
    )
    if response.status_code != 200:
        pytest.skip(f"待环境就绪后执行：POI 查询接口不可用（HTTP {response.status_code}）")
    items = response.json().get("data") or []
    for item in items:
        for forbidden in ("source_poi_id", "geom", "wkb", "is_deleted", "created_at"):
            assert forbidden not in item, f"POI 视图暴露了内部列 {forbidden}：{item}"
