"""AISSPRO A5 · 安全用例 —— 敏感操作审计日志（评审问题 15）。

看板要求：「日志审计（导出 / 权限变更）」，责任人 @Backend，切片 V3。

A2 的实现方式：``@Audited`` 注解 + ``AuditAspect`` 切面，向名为 ``AUDIT`` 的
独立日志器输出单行结构化记录（动作 / 执行人 / 来源 IP / URI / 耗时 / 结果 / 异常码），
且请求参数一律经 ``MaskingUtils.maskText`` 脱敏。

断言分两层：
1. **结构断言（立即可执行）** —— 静态校验敏感操作已标注审计、审计字段齐全、
   审计实现不含明文凭据输出；
2. **运行时断言（需后端日志可读）** —— 设置 ``AISS_BACKEND_LOG_FILE`` 后
   断言真实审计日志出现且字段完整、参数已脱敏。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.security]

#: A2 后端源码目录
BACKEND_SRC = Path(__file__).resolve().parents[2] / "04_后端项目" / "src" / "main" / "java"
#: 审计切面与注解
AUDIT_ASPECT = BACKEND_SRC / "com" / "xiangmeng" / "locationsystem" / "audit" / "AuditAspect.java"
AUDITED_ANNOTATION = BACKEND_SRC / "com" / "xiangmeng" / "locationsystem" / "audit" / "Audited.java"
#: 审计日志输出文件（运行时断言）
LOG_FILE = os.environ.get("AISS_BACKEND_LOG_FILE", "")

#: 必须纳入审计的敏感操作
SENSITIVE_ACTIONS = ("LOCATION_EVALUATE", "LOCATION_SAVE", "LOCATION_QUERY", "POI_QUERY")


def _read(path: Path) -> str:
    """读取文件内容。"""
    return path.read_text(encoding="utf-8") if path.exists() else ""


# ---------------------------------------------------------------------------
# 结构断言（静态，立即可执行）
# ---------------------------------------------------------------------------
def test_audit_annotation_exists_with_action_and_sensitive_flag() -> None:
    """断言：@Audited 注解具备动作名与敏感标记两个属性。"""
    content = _read(AUDITED_ANNOTATION)
    assert content, f"未找到审计注解：{AUDITED_ANNOTATION}"
    assert "String value()" in content, "审计注解缺少动作名属性"
    assert "boolean sensitive()" in content, "审计注解缺少敏感标记属性"


def test_audit_aspect_uses_dedicated_logger() -> None:
    """断言：审计日志写入独立命名的日志器（便于集中采集与告警）。"""
    content = _read(AUDIT_ASPECT)
    assert content, f"未找到审计切面：{AUDIT_ASPECT}"
    assert 'getLogger("AUDIT")' in content, "审计切面未使用独立 AUDIT 日志器"


def test_audit_aspect_records_required_fields() -> None:
    """断言：审计记录包含动作、执行人、URI、耗时、结果五类字段。"""
    content = _read(AUDIT_ASPECT)
    for field in ("action=", "user=", "uri=", "durationMs=", "result="):
        assert field in content, f"审计日志缺少字段 {field}"


def test_audit_aspect_masks_parameters() -> None:
    """断言：审计参数经脱敏处理后才落日志。"""
    content = _read(AUDIT_ASPECT)
    assert "MaskingUtils.maskText" in content, "审计参数未脱敏"


def test_audit_aspect_does_not_log_credentials() -> None:
    """断言：审计实现中不出现口令 / 令牌字段的字面量输出。"""
    content = _read(AUDIT_ASPECT)
    for forbidden in ("password", "rawPassword", "token", "secret"):
        assert forbidden not in content, f"审计实现疑似输出敏感字段 {forbidden}"


def test_sensitive_operations_are_annotated() -> None:
    """断言：评估 / 保存 / 查询 / POI 查询等敏感操作均标注了 @Audited。"""
    content = _read(BACKEND_SRC / "com" / "xiangmeng" / "locationsystem" / "location" / "controller" / "LocationController.java")
    poi_content = _read(BACKEND_SRC / "com" / "xiangmeng" / "locationsystem" / "location" / "controller" / "PoiController.java")
    annotated = set(re.findall(r'@Audited\("([A-Z_]+)"\)', content + poi_content))
    for action in SENSITIVE_ACTIONS:
        assert action in annotated, f"敏感操作 {action} 未标注 @Audited（已标注：{sorted(annotated)}）"


# ---------------------------------------------------------------------------
# 运行时断言
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not LOG_FILE, reason="待环境就绪后执行：未设置 AISS_BACKEND_LOG_FILE")
def test_audit_log_is_written_for_sensitive_operation(backend_client, auth_headers) -> None:
    """断言：执行敏感操作后产生审计日志，且字段完整。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    log_path = Path(LOG_FILE)
    if not log_path.exists():
        pytest.skip(f"待环境就绪后执行：审计日志文件不存在（{log_path}）")

    before = log_path.read_text(encoding="utf-8", errors="ignore")
    response = backend_client.post(
        "/api/v1/locations/evaluate", json=evaluate_request(), headers=auth_headers
    )
    assert response.status_code == 200, response.text

    after = log_path.read_text(encoding="utf-8", errors="ignore")
    new_lines = [
        line for line in after[len(before):].splitlines() if "AUDIT" in line and "LOCATION_EVALUATE" in line
    ]
    assert new_lines, "未产生 LOCATION_EVALUATE 审计日志"
    line = new_lines[-1]
    assert "user=" in line and "uri=" in line and "durationMs=" in line and "result=" in line, line
    assert "SUCCESS" in line, line


@pytest.mark.skipif(not LOG_FILE, reason="待环境就绪后执行：未设置 AISS_BACKEND_LOG_FILE")
@pytest.mark.xfail(
    strict=True,
    reason=(
        "缺陷 D-007（**日志脱敏未生效**，已登记）：实测日志文件出现**未脱敏的完整手机号**，"
        "来自 MyBatis DEBUG 级 SQL 参数日志（local profile 的 "
        "`com.xiangmeng.locationsystem: DEBUG`）—— "
        "`LocationMapper.insert ==> Parameters: QA-审计脱敏用例 13812345678(String), ...`。"
        "该路径绕过了审计切片的脱敏。生产 profile 为 INFO 不受影响，"
        "但联调 / 测试环境的日志仍含明文个人信息，与合同脱敏条款冲突。"
        "修复后本用例转为 XPASS 并需移除标记。"
    ),
)
def test_audit_log_masks_sensitive_parameters(backend_client, auth_headers) -> None:
    """断言：审计日志中不出现未脱敏的完整手机号。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    log_path = Path(LOG_FILE)
    if not log_path.exists():
        pytest.skip(f"待环境就绪后执行：审计日志文件不存在（{log_path}）")

    backend_client.post(
        "/api/v1/locations",
        json={
            "name": "QA-审计脱敏用例 13812345678",
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    content = log_path.read_text(encoding="utf-8", errors="ignore")
    assert "13812345678" not in content, "审计日志中出现了未脱敏的完整手机号"


@pytest.mark.skipif(not LOG_FILE, reason="待环境就绪后执行：未设置 AISS_BACKEND_LOG_FILE")
@pytest.mark.xfail(
    strict=True,
    reason=(
        "缺陷 D-007（**审计参数未落字段值**，已登记）：实测 AUDIT 行记录的是 DTO 的 "
        "`Object.toString()`（`params=...SaveLocationRequest@60030a70`）—— "
        "`SaveLocationRequest` / `EvaluateLocationRequest` 未实现 `toString()`，"
        "故 `MaskingUtils.maskText` 对一个哈希串做掩码，**脱敏意图未落地**："
        "日志里既没有明文参数、也没有脱敏后的参数值。"
        "需二选一：①给 DTO 实现 `toString()` 让掩码真正作用于字段值；"
        "②明确「审计不记录参数值」并移除误导性的掩码调用。"
        "修复后本用例转为 XPASS 并需移除标记。"
    ),
)
def test_audit_log_contains_masked_parameter_values(backend_client, auth_headers) -> None:
    """断言：审计日志中出现**脱敏后**的参数值（可追溯但不可还原）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    log_path = Path(LOG_FILE)
    if not log_path.exists():
        pytest.skip(f"待环境就绪后执行：审计日志文件不存在（{log_path}）")

    backend_client.post(
        "/api/v1/locations",
        json={
            "name": "QA-审计脱敏用例 13812345678",
            "longitude": 121.4737,
            "latitude": 31.2304,
            "brand_type": "餐饮",
            "budget_per_sqm": 800,
        },
        headers=auth_headers,
    )
    content = log_path.read_text(encoding="utf-8", errors="ignore")
    assert "138****5678" in content, "审计日志中未找到脱敏后的手机号片段"
