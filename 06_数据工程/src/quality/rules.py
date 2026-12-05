"""数据质量校验规则（US-016）。

覆盖三大质量维度 + 支撑维度：

===========  ==========  ====================================================
规则族        维度        说明
===========  ==========  ====================================================
DQ-C-*        完整性      必填字段非空率
DQ-U-*        唯一性      自然键 / 源系统键重复
DQ-V-*        有效性      数值范围、取值域、坐标合法
DQ-T-*        时效性      快照日期距今天数
DQ-S-*        一致性      跨源坐标偏差、跨表参照完整性
DQ-D-*        分布合理性  分类占比 / 数值分布是否落在合理区间
===========  ==========  ====================================================

规则实现全部基于 pandas，**不依赖数据库连接**，可直接对 fixture 或查询结果执行。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

import pandas as pd

__all__ = [
    "QualityRuleResult",
    "QualityReport",
    "QualityChecker",
    "DEFAULT_THRESHOLDS",
]

#: 默认阈值（可被调用方覆盖）
DEFAULT_THRESHOLDS: Dict[str, float] = {
    "completeness_min_ratio": 0.99,
    "null_max_ratio": 0.05,
    "duplicate_max_count": 0,
    "coordinate_max_delta": 0.0005,
    "freshness_max_days": 30,
    "category_min_ratio": 0.005,
    "rating_min": 0.0,
    "rating_max": 5.0,
}


@dataclass(frozen=True)
class QualityRuleResult:
    """单条质量规则的执行结果。"""

    rule_id: str
    name: str
    dimension: str
    severity: str
    passed: bool
    threshold: str
    metric: float
    message: str

    def to_dict(self) -> Dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "dimension": self.dimension,
            "severity": self.severity,
            "passed": self.passed,
            "threshold": self.threshold,
            "metric": self.metric,
            "message": self.message,
        }


@dataclass
class QualityReport:
    """数据集质量报告（US-016）。"""

    dataset: str
    data_source: str = "FIXTURE"
    generated_at: str = ""
    row_count: int = 0
    results: List[QualityRuleResult] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """是否全部规则通过（``severity=HIGH`` 的规则为阻断项）。"""
        return all(result.passed for result in self.results if result.severity == "HIGH")

    @property
    def score(self) -> float:
        """质量得分（通过规则数 / 总规则数），单位 %。"""
        if not self.results:
            return 100.0
        return round(100.0 * sum(1 for r in self.results if r.passed) / len(self.results), 2)

    def failures(self) -> List[QualityRuleResult]:
        """返回未通过的规则。"""
        return [result for result in self.results if not result.passed]

    def to_dict(self) -> Dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "dataset": self.dataset,
            "data_source": self.data_source,
            "generated_at": self.generated_at,
            "row_count": self.row_count,
            "passed": self.passed,
            "score": self.score,
            "results": [result.to_dict() for result in self.results],
            "notes": list(self.notes),
        }

    def to_markdown(self) -> str:
        """渲染为 Markdown 质量报告。"""
        lines = [
            f"# 数据质量报告 · {self.dataset}",
            "",
            "| 项 | 值 |",
            "|---|---|",
            f"| 数据集 | {self.dataset} |",
            f"| 数据来源 | `{self.data_source}` |",
            f"| 生成时间 | {self.generated_at} |",
            f"| 记录数 | {self.row_count} |",
            f"| 质量得分 | {self.score}% |",
            f"| 总体结论 | {'通过' if self.passed else '不通过（存在 HIGH 级问题）'} |",
            "",
            "## 规则明细",
            "",
            "| 规则号 | 规则名 | 维度 | 级别 | 阈值 | 实测 | 结论 | 说明 |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for result in self.results:
            lines.append(
                f"| {result.rule_id} | {result.name} | {result.dimension} | {result.severity} | "
                f"{result.threshold} | {result.metric} | "
                f"{'✅ 通过' if result.passed else '❌ 未通过'} | {result.message} |"
            )
        if self.notes:
            lines.extend(["", "## 备注", ""])
            lines.extend(f"- {note}" for note in self.notes)
        lines.append("")
        return "\n".join(lines)


class QualityChecker:
    """数据集质量检查器。"""

    def __init__(self, thresholds: Optional[Dict[str, float]] = None) -> None:
        """初始化检查器。

        Args:
            thresholds: 阈值覆盖项。
        """
        self.thresholds = {**DEFAULT_THRESHOLDS, **(thresholds or {})}

    # ------------------------------------------------------------------
    # 单项规则
    # ------------------------------------------------------------------
    def check_completeness(
        self,
        df: pd.DataFrame,
        required_columns: Sequence[str],
        rule_id: str = "DQ-C-001",
        name: str = "必填字段完整性",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验必填字段非空率。

        Args:
            df: 数据集。
            required_columns: 必填列。
            rule_id: 规则号。
            name: 规则名。
            severity: 严重级别。

        Returns:
            规则执行结果。
        """
        if df.empty:
            return QualityRuleResult(
                rule_id, name, "完整性", severity, True, "≥0", 100.0, "数据集为空，跳过"
            )
        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            return QualityRuleResult(
                rule_id,
                name,
                "完整性",
                severity,
                False,
                "列必须存在",
                0.0,
                f"缺少必需列: {', '.join(missing)}",
            )
        ratio = float((1.0 - df[list(required_columns)].isna().mean().mean()))
        threshold = self.thresholds["completeness_min_ratio"]
        return QualityRuleResult(
            rule_id,
            name,
            "完整性",
            severity,
            ratio >= threshold,
            f"≥{threshold:.0%}",
            round(ratio, 6),
            f"必填字段平均非空率 {ratio:.4%}",
        )

    def check_null_ratio(
        self,
        df: pd.DataFrame,
        column: str,
        rule_id: str = "DQ-C-002",
        name: str = "",
        severity: str = "MEDIUM",
    ) -> QualityRuleResult:
        """校验单列空值率上限。"""
        label = name or f"{column} 空值率"
        if df.empty or column not in df.columns:
            return QualityRuleResult(
                rule_id, label, "完整性", severity, True, "≤5%", 0.0, "列不存在或数据集为空，跳过"
            )
        ratio = float(df[column].isna().mean())
        threshold = self.thresholds["null_max_ratio"]
        return QualityRuleResult(
            rule_id,
            label,
            "完整性",
            severity,
            ratio <= threshold,
            f"≤{threshold:.0%}",
            round(ratio, 6),
            f"{column} 空值率 {ratio:.4%}",
        )

    def check_uniqueness(
        self,
        df: pd.DataFrame,
        key_columns: Sequence[str],
        rule_id: str = "DQ-U-001",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验自然键唯一性。"""
        label = name or f"{'+'.join(key_columns)} 唯一性"
        if df.empty or any(col not in df.columns for col in key_columns):
            return QualityRuleResult(
                rule_id,
                label,
                "唯一性",
                severity,
                True,
                "0 重复",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        duplicated = int(df.duplicated(subset=list(key_columns)).sum())
        return QualityRuleResult(
            rule_id,
            label,
            "唯一性",
            severity,
            duplicated <= self.thresholds["duplicate_max_count"],
            "0 重复",
            float(duplicated),
            f"重复键行数 {duplicated}",
        )

    def check_range(
        self,
        df: pd.DataFrame,
        column: str,
        minimum: Optional[float] = None,
        maximum: Optional[float] = None,
        rule_id: str = "DQ-V-001",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验数值范围。

        Args:
            df: 数据集。
            column: 目标列。
            minimum: 下界（含）。
            maximum: 上界（含）。
            rule_id: 规则号。
            name: 规则名。
            severity: 严重级别。

        Returns:
            规则执行结果。
        """
        label = name or f"{column} 取值范围"
        if df.empty or column not in df.columns:
            return QualityRuleResult(
                rule_id,
                label,
                "有效性",
                severity,
                True,
                "在范围内",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        values = pd.to_numeric(df[column], errors="coerce").dropna()
        if values.empty:
            return QualityRuleResult(
                rule_id, label, "有效性", severity, False, "在范围内", 0.0, "数值全部为空或不可解析"
            )
        invalid = 0
        if minimum is not None:
            invalid += int((values < minimum).sum())
        if maximum is not None:
            invalid += int((values > maximum).sum())
        lower = "-∞" if minimum is None else str(minimum)
        upper = "+∞" if maximum is None else str(maximum)
        bounds = f"[{lower}, {upper}]"
        return QualityRuleResult(
            rule_id,
            label,
            "有效性",
            severity,
            invalid == 0,
            bounds,
            float(invalid),
            f"越界行数 {invalid}",
        )

    def check_domain(
        self,
        df: pd.DataFrame,
        column: str,
        allowed: Iterable[str],
        rule_id: str = "DQ-V-002",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验取值域（枚举合法性）。"""
        label = name or f"{column} 取值域"
        allowed_set = set(allowed)
        if df.empty or column not in df.columns:
            return QualityRuleResult(
                rule_id,
                label,
                "有效性",
                severity,
                True,
                "取值域内",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        values = df[column].dropna().astype(str)
        invalid = int((~values.isin(allowed_set)).sum())
        return QualityRuleResult(
            rule_id,
            label,
            "有效性",
            severity,
            invalid == 0,
            f"∈{{{', '.join(sorted(allowed_set))}}}",
            float(invalid),
            f"越界取值行数 {invalid}",
        )

    def check_freshness(
        self,
        df: pd.DataFrame,
        date_column: str,
        today: Optional[date] = None,
        rule_id: str = "DQ-T-001",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验数据时效性（快照日期距今天数）。"""
        label = name or "数据时效性"
        if df.empty or date_column not in df.columns:
            return QualityRuleResult(
                rule_id,
                label,
                "时效性",
                severity,
                True,
                "≤30 天",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        stamps = pd.to_datetime(df[date_column], errors="coerce").dropna()
        if stamps.empty:
            return QualityRuleResult(
                rule_id, label, "时效性", severity, False, "≤30 天", 999.0, "快照日期全部无法解析"
            )
        reference = today or date.today()
        age_days = (reference - stamps.max().date()).days
        threshold = int(self.thresholds["freshness_max_days"])
        return QualityRuleResult(
            rule_id,
            label,
            "时效性",
            severity,
            age_days <= threshold,
            f"≤{threshold} 天",
            float(age_days),
            f"最新快照日期 {stamps.max().date()}，距今 {age_days} 天",
        )

    def check_coordinate_consistency(
        self,
        df: pd.DataFrame,
        group_columns: Sequence[str],
        longitude_column: str = "longitude",
        latitude_column: str = "latitude",
        rule_id: str = "DQ-S-001",
        name: str = "",
        severity: str = "MEDIUM",
    ) -> QualityRuleResult:
        """校验同一分组内坐标的一致性（跨源偏差）。"""
        label = name or "跨源坐标一致性"
        required = [longitude_column, latitude_column]
        if df.empty or any(col not in df.columns for col in required):
            return QualityRuleResult(
                rule_id,
                label,
                "一致性",
                severity,
                True,
                "≤0.0005 度",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        threshold = self.thresholds["coordinate_max_delta"]
        worst = 0.0
        group_columns = [col for col in group_columns if col in df.columns]
        if group_columns:
            spread_lon = df.groupby(group_columns)[longitude_column].agg(
                lambda s: s.max() - s.min()
            )
            spread_lat = df.groupby(group_columns)[latitude_column].agg(lambda s: s.max() - s.min())
            worst = float(
                max(
                    spread_lon.max() if len(spread_lon) else 0.0,
                    spread_lat.max() if len(spread_lat) else 0.0,
                )
            )
        else:
            worst = float(
                max(
                    df[longitude_column].max() - df[longitude_column].min(),
                    df[latitude_column].max() - df[latitude_column].min(),
                )
            )
        return QualityRuleResult(
            rule_id,
            label,
            "一致性",
            severity,
            worst <= threshold,
            f"≤{threshold} 度",
            round(worst, 8),
            f"分组内最大坐标偏差 {worst:.6f} 度",
        )

    def check_referential_integrity(
        self,
        child_df: pd.DataFrame,
        parent_keys: Iterable[Any],
        child_key: str,
        rule_id: str = "DQ-S-002",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验参照完整性（子表外键必须存在于父表）。"""
        label = name or f"{child_key} 参照完整性"
        if child_df.empty or child_key not in child_df.columns:
            return QualityRuleResult(
                rule_id,
                label,
                "一致性",
                severity,
                True,
                "0 孤儿",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        parent_set = set(parent_keys)
        orphans = int((~child_df[child_key].isin(parent_set)).sum())
        return QualityRuleResult(
            rule_id,
            label,
            "一致性",
            severity,
            orphans == 0,
            "0 孤儿",
            float(orphans),
            f"孤儿记录行数 {orphans}",
        )

    def check_distribution(
        self,
        df: pd.DataFrame,
        column: str,
        rule_id: str = "DQ-D-001",
        name: str = "",
        severity: str = "LOW",
    ) -> QualityRuleResult:
        """校验分类分布合理性（最小占比不低于阈值，避免数据倾斜/退化）。"""
        label = name or f"{column} 分布合理性"
        if df.empty or column not in df.columns:
            return QualityRuleResult(
                rule_id,
                label,
                "分布合理性",
                severity,
                True,
                f"最小占比≥{self.thresholds['category_min_ratio']:.1%}",
                0.0,
                "列不存在或数据集为空，跳过",
            )
        counts = df[column].dropna().value_counts(normalize=True)
        if counts.empty:
            return QualityRuleResult(
                rule_id, label, "分布合理性", severity, False, "非空", 0.0, "取值为空"
            )
        min_ratio = float(counts.min())
        threshold = self.thresholds["category_min_ratio"]
        return QualityRuleResult(
            rule_id,
            label,
            "分布合理性",
            severity,
            min_ratio >= threshold,
            f"最小占比≥{threshold:.1%}",
            round(min_ratio, 6),
            f"最小类别占比 {min_ratio:.4%}（类别数 {len(counts)}）",
        )

    def check_positive(
        self,
        df: pd.DataFrame,
        column: str,
        rule_id: str = "DQ-V-003",
        name: str = "",
        severity: str = "HIGH",
    ) -> QualityRuleResult:
        """校验数值列必须为正（人口密度、租金、客流等）。"""
        label = name or f"{column} 为正"
        if df.empty or column not in df.columns:
            return QualityRuleResult(
                rule_id, label, "有效性", severity, True, ">0", 0.0, "列不存在或数据集为空，跳过"
            )
        values = pd.to_numeric(df[column], errors="coerce").dropna()
        if values.empty:
            return QualityRuleResult(
                rule_id, label, "有效性", severity, False, ">0", 0.0, "数值全部为空"
            )
        invalid = int((values <= 0).sum())
        return QualityRuleResult(
            rule_id,
            label,
            "有效性",
            severity,
            invalid == 0,
            ">0",
            float(invalid),
            f"非正数行数 {invalid}",
        )

    # ------------------------------------------------------------------
    # 组合执行
    # ------------------------------------------------------------------
    def run_all(
        self,
        df: pd.DataFrame,
        dataset: str,
        data_source: str = "FIXTURE",
        rules: Optional[Sequence[Callable[[], QualityRuleResult]]] = None,
        notes: Optional[Sequence[str]] = None,
    ) -> QualityReport:
        """执行全部规则并生成报告。

        Args:
            df: 数据集。
            dataset: 数据集名称。
            data_source: 数据来源标识。
            rules: 自定义规则序列。
            notes: 报告备注。

        Returns:
            质量报告。
        """
        report = QualityReport(
            dataset=dataset,
            data_source=data_source,
            generated_at=datetime.now().isoformat(timespec="seconds"),
            row_count=int(len(df)),
            notes=list(notes or []),
        )
        for rule in rules or []:
            report.results.append(rule())
        return report
