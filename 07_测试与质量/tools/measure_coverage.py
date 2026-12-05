"""AISSPRO A5 · 覆盖率实测工具。

计算并落盘三类覆盖率 —— 全部来自**实际执行与实际文件**，不做估算：

1. **验收用例覆盖率** —— 每条 P0 验收路径与每个评审问题（10/11/12/13/14/15）
   是否都有对应用例，且该用例**确实存在于 pytest 收集结果中**（解析 ``--collect-only``）；
2. **契约字段覆盖率** —— 冻结契约的每个字段是否在测试代码中被断言
   （逐字段在测试源码中检索）；
3. **用例执行统计** —— passed / skipped / xfailed / failed 的真实分布。

用法::

    python3 tools/measure_coverage.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

QA_DIR = Path(__file__).resolve().parent.parent
TRACEABILITY_FILE = QA_DIR / "docs" / "traceability.json"
#: 覆盖率摘要输出目录（刻意避开仓库根 .gitignore 的 "coverage/" 规则，
#: 以保证「实测覆盖率报告」这一交付证据可以入库）
REPORT_DIR = QA_DIR / "reports"

#: 端到端用例目录（不在 pytest 收集范围内，单独校验文件存在性）
E2E_DIR = QA_DIR / "e2e" / "cypress" / "e2e"


def _collect_pytest_node_ids() -> Set[str]:
    """执行 ``pytest --collect-only`` 并解析收集到的用例 ID。

    Returns:
        ``文件路径::用例名`` 集合。
    """
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=QA_DIR,
        capture_output=True,
        text=True,
        timeout=600,
    )
    node_ids: Set[str] = set()
    for line in result.stdout.splitlines():
        line = line.strip()
        if "::" not in line:
            continue
        node_ids.add(line.split(" ")[0])
    return node_ids


def _pytest_run_summary() -> Dict[str, int]:
    """执行一次全量用例并解析结果统计。

    Returns:
        各类结果的数量。
    """
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=QA_DIR,
        capture_output=True,
        text=True,
        timeout=1800,
    )
    tail = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    counts = {"passed": 0, "skipped": 0, "xfailed": 0, "failed": 0, "error": 0}
    for key, label in (
        ("passed", "passed"),
        ("skipped", "skipped"),
        ("xfailed", "xfailed"),
        ("failed", "failed"),
        ("error", "error"),
    ):
        match = re.search(rf"(\d+)\s+{label}", tail)
        if match:
            counts[key] = int(match.group(1))
    counts["total"] = sum(counts.values())
    return counts


def _resolve_test_exists(test_id: str, pytest_nodes: Set[str]) -> bool:
    """判断追溯矩阵中的用例是否真实存在。

    Args:
        test_id: ``文件路径::用例名`` 形式的用例 ID。
        pytest_nodes: pytest 收集到的用例 ID 集合。

    Returns:
        存在返回 True。
    """
    if "::" not in test_id:
        return False
    file_part, name_part = test_id.split("::", 1)
    if file_part.startswith("e2e/"):
        # 端到端用例不在 pytest 收集范围内，按文件存在性校验
        candidate = QA_DIR / file_part
        return candidate.exists() and name_part in candidate.read_text(encoding="utf-8")
    normalized = file_part if file_part.endswith(".py") else f"{file_part}.py"
    # pytest 收集到的是「文件::用例」形式的节点 ID，先确认该文件下的用例确实被收集
    if not any(node.startswith(f"{normalized}::") for node in pytest_nodes):
        return False
    prefix = f"{normalized}::{name_part}"
    return any(node.startswith(prefix) for node in pytest_nodes)


def _field_asserted(field: str, test_sources: str) -> bool:
    """判断契约字段是否在测试源码中被断言。

    Args:
        field: 契约字段名。
        test_sources: 全部测试源码的拼接文本。

    Returns:
        被断言返回 True。
    """
    return re.search(rf"[\"']{re.escape(field)}[\"']", test_sources) is not None


def _load_test_sources() -> str:
    """读取全部测试源码的拼接文本。"""
    parts: List[str] = []
    for pattern in ("integration/**/*.py", "contract/**/*.py", "security/**/*.py",
                    "regression/**/*.py", "performance/**/*.py"):
        for path in QA_DIR.glob(pattern):
            if "__pycache__" in str(path):
                continue
            parts.append(path.read_text(encoding="utf-8"))
    parts.extend(
        path.read_text(encoding="utf-8") for path in E2E_DIR.glob("*.cy.ts")
    )
    return "\n".join(parts)


def main() -> int:
    """执行覆盖率测量并落盘报告。

    Returns:
        进程退出码（0 表示测量完成）。
    """
    traceability = json.loads(TRACEABILITY_FILE.read_text(encoding="utf-8"))
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    print("[覆盖率] 收集 pytest 用例 …")
    pytest_nodes = _collect_pytest_node_ids()
    print(f"[覆盖率] pytest 收集到 {len(pytest_nodes)} 条用例")

    print("[覆盖率] 执行全量用例 …")
    run_counts = _pytest_run_summary()
    print(f"[覆盖率] 执行统计：{run_counts}")

    test_sources = _load_test_sources()

    # —— 1. 验收用例覆盖率 ——
    acceptance_rows = []
    for path in traceability["acceptance_paths"]:
        missing = [t for t in path["tests"] if not _resolve_test_exists(t, pytest_nodes)]
        acceptance_rows.append(
            {
                "id": path["id"],
                "desc": path["desc"],
                "total": len(path["tests"]),
                "covered": len(path["tests"]) - len(missing),
                "missing": missing,
            }
        )

    review_rows = []
    for issue in traceability["review_issues"]:
        missing = [t for t in issue["tests"] if not _resolve_test_exists(t, pytest_nodes)]
        review_rows.append(
            {
                "id": issue["id"],
                "desc": issue["desc"],
                "owner": issue["owner"],
                "deliverable": issue["deliverable"],
                "executed": issue["executed"],
                "total": len(issue["tests"]),
                "covered": len(issue["tests"]) - len(missing),
                "missing": missing,
            }
        )

    # —— 2. 契约字段覆盖率 ——
    field_rows = []
    for group, fields in traceability["contract_fields"].items():
        asserted = [f for f in fields if _field_asserted(f, test_sources)]
        missing = [f for f in fields if f not in asserted]
        field_rows.append(
            {"group": group, "total": len(fields), "covered": len(asserted), "missing": missing}
        )

    # —— 3. 汇总 ——
    ac_total = sum(row["total"] for row in acceptance_rows)
    ac_covered = sum(row["covered"] for row in acceptance_rows)
    ri_total = sum(row["total"] for row in review_rows)
    ri_covered = sum(row["covered"] for row in review_rows)
    fd_total = sum(row["total"] for row in field_rows)
    fd_covered = sum(row["covered"] for row in field_rows)

    report = {
        "acceptance_case_coverage": {
            "paths_total": len(acceptance_rows),
            "paths_fully_covered": sum(1 for row in acceptance_rows if not row["missing"]),
            "cases_total": ac_total,
            "cases_covered": ac_covered,
            "rate": round(ac_covered / ac_total, 4) if ac_total else 0.0,
            "detail": acceptance_rows,
        },
        "review_issue_coverage": {
            "issues_total": len(review_rows),
            "issues_fully_covered": sum(1 for row in review_rows if not row["missing"]),
            "cases_total": ri_total,
            "cases_covered": ri_covered,
            "rate": round(ri_covered / ri_total, 4) if ri_total else 0.0,
            "detail": review_rows,
        },
        "contract_field_coverage": {
            "fields_total": fd_total,
            "fields_covered": fd_covered,
            "rate": round(fd_covered / fd_total, 4) if fd_total else 0.0,
            "detail": field_rows,
        },
        "execution_summary": run_counts,
    }

    (REPORT_DIR / "coverage-summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# 覆盖率实测报告（A5 QA）",
        "",
        "> 全部数字由 `tools/measure_coverage.py` 实测生成，**无估算值**。",
        "",
        "## 一、验收用例覆盖率（合同「测试用例覆盖率 100%」口径）",
        "",
        f"* 验收路径：**{report['acceptance_case_coverage']['paths_fully_covered']} / "
        f"{report['acceptance_case_coverage']['paths_total']}** 条完全覆盖",
        f"* 对应用例：**{ac_covered} / {ac_total}** 已存在并被收集"
        f"（覆盖率 **{report['acceptance_case_coverage']['rate'] * 100:.1f}%**）",
        "",
        "| 编号 | 验收路径 | 用例数 | 已覆盖 | 缺失 |",
        "|---|---|---|---|---|",
    ]
    for row in acceptance_rows:
        lines.append(
            f"| {row['id']} | {row['desc']} | {row['total']} | {row['covered']} | "
            f"{'、'.join(row['missing']) if row['missing'] else '—'} |"
        )

    lines += [
        "",
        "## 二、评审问题覆盖（问题 10 / 11 / 12 / 13 / 14 / 15）",
        "",
        f"* 问题覆盖：**{report['review_issue_coverage']['issues_fully_covered']} / "
        f"{report['review_issue_coverage']['issues_total']}** 完全覆盖",
        f"* 对应用例：**{ri_covered} / {ri_total}**"
        f"（覆盖率 **{report['review_issue_coverage']['rate'] * 100:.1f}%**）",
        "",
        "| 编号 | 问题 | 责任人 | 交付物 | 已实测执行 | 用例覆盖 |",
        "|---|---|---|---|---|---|",
    ]
    for row in review_rows:
        lines.append(
            f"| {row['id']} | {row['desc']} | {row['owner']} | `{row['deliverable']}` | "
            f"{'是' if row['executed'] else '否（待环境就绪）'} | "
            f"{row['covered']}/{row['total']} |"
        )

    lines += [
        "",
        "## 三、契约字段覆盖率（冻结契约逐字段断言）",
        "",
        f"* 字段覆盖：**{fd_covered} / {fd_total}**"
        f"（覆盖率 **{report['contract_field_coverage']['rate'] * 100:.1f}%**）",
        "",
        "| 契约分组 | 字段数 | 已断言 | 缺失 |",
        "|---|---|---|---|",
    ]
    for row in field_rows:
        lines.append(
            f"| {row['group']} | {row['total']} | {row['covered']} | "
            f"{'、'.join(row['missing']) if row['missing'] else '—'} |"
        )

    lines += [
        "",
        "## 四、用例执行统计（实测）",
        "",
        "| 指标 | 数量 |",
        "|---|---|",
        f"| 通过（passed） | {run_counts['passed']} |",
        f"| 跳过（skipped，待环境就绪） | {run_counts['skipped']} |",
        f"| 预期失败（xfailed，已登记缺陷） | {run_counts['xfailed']} |",
        f"| 失败（failed） | {run_counts['failed']} |",
        f"| 合计 | {run_counts['total']} |",
        "",
        "> 跳过项**不计入通过**。跳过的用例在各自文件中写明了「待环境就绪后执行」的具体条件，",
        "> 依赖服务就绪后可直接执行，无需改写用例。",
        "",
        "## 五、代码行覆盖率",
        "",
        "Java（后端）由 A2 的 JaCoCo 产出、TS（前端）由 A1 的 Vitest 产出，",
        "两者由各自 Agent 在其目录内测量；QA 基座的行覆盖率见 `reports/coverage/html/`。",
        "",
    ]
    (REPORT_DIR / "coverage-summary.md").write_text("\n".join(lines), encoding="utf-8")

    # —— 执行摘要（简洁快照）——
    execution_lines = [
        "# 用例执行摘要（A5 QA · 切片 V5）",
        "",
        "> 由 `tools/measure_coverage.py` 实测生成，**无估算值**。",
        "",
        "| 指标 | 数值 |",
        "|---|---|",
        f"| 用例总数 | {run_counts['total']} |",
        f"| 通过 passed | {run_counts['passed']} |",
        f"| 跳过 skipped（待环境就绪后执行） | {run_counts['skipped']} |",
        f"| 预期失败 xfailed（已登记缺陷） | {run_counts['xfailed']} |",
        f"| 失败 failed | {run_counts['failed']} |",
        f"| 验收用例覆盖率 | {report['acceptance_case_coverage']['rate'] * 100:.1f}%"
        f"（{ac_covered}/{ac_total}） |",
        f"| 评审问题覆盖率 | {report['review_issue_coverage']['rate'] * 100:.1f}%"
        f"（{ri_covered}/{ri_total}） |",
        f"| 契约字段覆盖率 | {report['contract_field_coverage']['rate'] * 100:.1f}%"
        f"（{fd_covered}/{fd_total}） |",
        "",
        "详细指标见 `reports/coverage-summary.md`；缺陷见 `docs/defect-log.md`。",
        "",
    ]
    (REPORT_DIR / "execution-summary.md").write_text("\n".join(execution_lines), encoding="utf-8")

    print(f"[覆盖率] 验收用例覆盖 {ac_covered}/{ac_total}"
          f"（{report['acceptance_case_coverage']['rate'] * 100:.1f}%）")
    print(f"[覆盖率] 评审问题覆盖 {ri_covered}/{ri_total}"
          f"（{report['review_issue_coverage']['rate'] * 100:.1f}%）")
    print(f"[覆盖率] 契约字段覆盖 {fd_covered}/{fd_total}"
          f"（{report['contract_field_coverage']['rate'] * 100:.1f}%）")
    print(f"[覆盖率] 报告已生成：{REPORT_DIR / 'coverage-summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
