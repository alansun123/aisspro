"""数据质量规则单元测试（US-016）。"""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from src.quality.datasets import build_reports
from src.quality.rules import QualityChecker, QualityReport, QualityRuleResult


@pytest.fixture()
def checker() -> QualityChecker:
    """质量检查器实例。"""
    return QualityChecker()


@pytest.fixture()
def sample_df() -> pd.DataFrame:
    """样例数据集。"""
    return pd.DataFrame(
        {
            "poi_key": ["SYN-1", "SYN-2", "SYN-3"],
            "name": ["示例A", "示例B", "示例C"],
            "category": ["餐饮", "零售", "餐饮"],
            "longitude": [121.4737, 121.4800, 121.4900],
            "latitude": [31.2304, 31.2400, 31.2500],
            "rating": [4.1, 4.5, 3.9],
            "address": ["地址A", "地址B", None],
            "data_source": ["FIXTURE", "FIXTURE", "FIXTURE"],
            "snapshot_date": ["2026-12-05", "2026-12-05", "2026-12-05"],
        }
    )


def test_completeness_pass(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """必填字段齐全时应通过。"""
    result = checker.check_completeness(sample_df, ["poi_key", "name", "category"])
    assert result.passed is True
    assert result.dimension == "完整性"


def test_completeness_fails_on_missing_column(
    checker: QualityChecker, sample_df: pd.DataFrame
) -> None:
    """缺少必需列时应不通过并指出列名。"""
    result = checker.check_completeness(sample_df, ["poi_key", "not_exist"])
    assert result.passed is False
    assert "not_exist" in result.message


def test_null_ratio_rule(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """空值率超阈值时不通过。"""
    assert checker.check_null_ratio(sample_df, "address").passed is False
    assert checker.check_null_ratio(sample_df, "name").passed is True


def test_uniqueness_rule(checker: QualityChecker) -> None:
    """重复键应被检出。"""
    duplicated = pd.DataFrame({"poi_key": ["A", "A"]})
    result = checker.check_uniqueness(duplicated, ["poi_key"])
    assert result.passed is False
    assert result.metric == 1.0


def test_domain_rule(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """取值域规则应检出越界值。"""
    good = checker.check_domain(sample_df, "category", ["餐饮", "零售"])
    assert good.passed is True
    bad = checker.check_domain(sample_df, "category", ["医疗"])
    assert bad.passed is False


def test_range_rule(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """范围规则应检出越界值。"""
    assert checker.check_range(sample_df, "longitude", -180, 180).passed is True
    assert checker.check_range(sample_df, "rating", 0, 5).passed is True
    assert checker.check_range(sample_df, "rating", 4.5, 5).passed is False


def test_positive_rule(checker: QualityChecker) -> None:
    """正值规则应检出 0 与负数。"""
    frame = pd.DataFrame({"population_density": [1.0, 0.0, -1.0]})
    result = checker.check_positive(frame, "population_density")
    assert result.passed is False
    assert result.metric == 2.0


def test_freshness_rule(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """时效性规则按快照日期与参考日期的差值判定。"""
    fresh = checker.check_freshness(sample_df, "snapshot_date", date(2026, 12, 6))
    assert fresh.passed is True
    stale = checker.check_freshness(sample_df, "snapshot_date", date(2027, 3, 1))
    assert stale.passed is False


def test_referential_integrity_rule(checker: QualityChecker) -> None:
    """参照完整性应检出孤儿记录。"""
    child = pd.DataFrame({"poi_id": [1, 2, 3]})
    result = checker.check_referential_integrity(child, [1, 2], "poi_id")
    assert result.passed is False
    assert result.metric == 1.0


def test_distribution_rule(checker: QualityChecker, sample_df: pd.DataFrame) -> None:
    """分布规则检出类别占比过低（最小类别占比 < 0.5%）。"""
    frame = pd.DataFrame({"category": ["餐饮"] * 999 + ["零售"]})
    result = checker.check_distribution(frame, "category")
    assert result.passed is False
    assert result.metric == pytest.approx(0.001, rel=1e-3)


def test_coordinate_consistency_rule(checker: QualityChecker) -> None:
    """同组坐标偏差超阈值时不通过。"""
    frame = pd.DataFrame(
        {
            "brand": ["A", "A", "B"],
            "longitude": [121.0, 121.01, 121.5],
            "latitude": [31.0, 31.0, 31.5],
        }
    )
    assert checker.check_coordinate_consistency(frame, ["brand"]).passed is False


def test_report_scoring_and_markdown() -> None:
    """报告得分与 Markdown 渲染。"""
    report = QualityReport(dataset="demo", row_count=10)
    report.results.append(
        QualityRuleResult("DQ-C-001", "完整性", "完整性", "HIGH", True, "≥99%", 1.0, "ok")
    )
    report.results.append(
        QualityRuleResult("DQ-T-001", "时效性", "时效性", "HIGH", False, "≤30", 99.0, "过期")
    )
    assert report.passed is False
    assert report.score == 50.0
    assert len(report.failures()) == 1
    markdown = report.to_markdown()
    assert "demo" in markdown
    assert "DQ-C-001" in markdown


def test_build_reports_on_real_fixtures(fixture_dir) -> None:
    """对仓库内合成数据执行全量规则，应全部通过。"""
    reports = build_reports(fixture_dir, today=date(2026, 12, 5))
    assert len(reports) == 5
    for report in reports:
        assert report.passed is True, f"{report.dataset} 存在未通过规则: {report.failures()}"
        assert report.score == 100.0
        assert report.data_source == "FIXTURE"
