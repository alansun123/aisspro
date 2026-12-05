"""数据集级质量规则集。

把「规则」与「数据集」绑定，供脚本与 Airflow 任务共用，保证同一份规则在
本地检查与管道检查中结果一致。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pandas as pd

from src.quality.rules import QualityChecker, QualityReport
from src.sources.base import read_fixture_csv
from src.sources.records import (
    COMPETITOR_FIELD_SPECS,
    POI_FIELD_SPECS,
    POPULATION_FIELD_SPECS,
    RENT_FIELD_SPECS,
    TRANSPORT_FIELD_SPECS,
)

__all__ = ["DATASET_RULES", "build_reports", "load_fixture_frames"]


def load_fixture_frames(fixture_dir: Path) -> Dict[str, pd.DataFrame]:
    """加载 fixture 数据集为 DataFrame。

    Args:
        fixture_dir: fixture 目录。

    Returns:
        数据集名 -> DataFrame。
    """
    frames = {
        "pois": pd.DataFrame(read_fixture_csv(fixture_dir / "pois.csv")),
        "population_density": pd.DataFrame(
            read_fixture_csv(fixture_dir / "population_density.csv")
        ),
        "rent_samples": pd.DataFrame(read_fixture_csv(fixture_dir / "rent_samples.csv")),
        "transport_stations": pd.DataFrame(
            read_fixture_csv(fixture_dir / "transport_stations.csv")
        ),
        "competitors": pd.DataFrame(read_fixture_csv(fixture_dir / "competitors.csv")),
    }
    for frame in frames.values():
        for column in ("longitude", "latitude"):
            if column in frame.columns:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frames


def _required(specs: Sequence) -> List[str]:
    """由字段规范取出必填字段名。"""
    return [spec.name for spec in specs if spec.required]


def build_reports(
    fixture_dir: Path,
    today: Optional[date] = None,
) -> List[QualityReport]:
    """对全部 fixture 数据集执行质量校验。

    Args:
        fixture_dir: fixture 目录。
        today: 时效性校验的参考日期（默认当天）。

    Returns:
        每个数据集一份质量报告。
    """
    checker = QualityChecker()
    frames = load_fixture_frames(fixture_dir)
    reports: List[QualityReport] = []

    pois = frames["pois"]
    reports.append(
        checker.run_all(
            pois,
            dataset="pois",
            data_source="FIXTURE",
            rules=[
                lambda: checker.check_completeness(
                    pois, _required(POI_FIELD_SPECS), "DQ-C-001", "POI 必填字段完整性"
                ),
                lambda: checker.check_uniqueness(
                    pois, ["poi_key"], "DQ-U-001", "POI 源系统键唯一性"
                ),
                lambda: checker.check_domain(
                    pois,
                    "category",
                    ["餐饮", "零售", "医疗", "教育", "交通", "办公", "休闲娱乐", "居住"],
                    "DQ-V-001",
                    "POI 业态取值域",
                ),
                lambda: checker.check_range(
                    pois, "longitude", -180, 180, "DQ-V-002", "POI 经度范围"
                ),
                lambda: checker.check_range(pois, "latitude", -90, 90, "DQ-V-003", "POI 纬度范围"),
                lambda: checker.check_range(pois, "rating", 0, 5, "DQ-V-004", "POI 评分范围"),
                lambda: checker.check_null_ratio(pois, "address", "DQ-C-002", "POI 地址空值率"),
                lambda: checker.check_freshness(
                    pois, "snapshot_date", today, "DQ-T-001", "POI 数据时效性"
                ),
                lambda: checker.check_distribution(pois, "category", "DQ-D-001", "POI 业态分布"),
                lambda: checker.check_domain(
                    pois, "data_source", ["LIVE", "FIXTURE"], "DQ-V-005", "POI 真实性标识"
                ),
            ],
            notes=["当前数据为 SYNTHETIC DATA（合成数据），data_source=FIXTURE"],
        )
    )

    population = frames["population_density"]
    reports.append(
        checker.run_all(
            population,
            dataset="population_density",
            data_source="FIXTURE",
            rules=[
                lambda: checker.check_completeness(
                    population,
                    _required(POPULATION_FIELD_SPECS),
                    "DQ-C-010",
                    "人口数据必填字段完整性",
                ),
                lambda: checker.check_uniqueness(
                    population, ["district_code"], "DQ-U-010", "行政区划代码唯一性"
                ),
                lambda: checker.check_positive(
                    population, "population_density", "DQ-V-010", "人口密度为正"
                ),
                lambda: checker.check_range(
                    population, "age_0_14_pct", 0, 100, "DQ-V-011", "0-14 岁人口占比范围"
                ),
                lambda: checker.check_freshness(
                    population, "snapshot_date", today, "DQ-T-010", "人口数据时效性"
                ),
            ],
        )
    )

    rents = frames["rent_samples"]
    reports.append(
        checker.run_all(
            rents,
            dataset="rent_samples",
            data_source="FIXTURE",
            rules=[
                lambda: checker.check_completeness(
                    rents, _required(RENT_FIELD_SPECS), "DQ-C-020", "租金样本必填字段完整性"
                ),
                lambda: checker.check_uniqueness(
                    rents, ["rent_key"], "DQ-U-020", "租金样本键唯一性"
                ),
                lambda: checker.check_positive(rents, "rent_per_sqm", "DQ-V-020", "租金单价为正"),
                lambda: checker.check_range(
                    rents, "rent_per_sqm", 100, 5000, "DQ-V-021", "租金单价合理区间"
                ),
                lambda: checker.check_freshness(
                    rents, "snapshot_date", today, "DQ-T-020", "租金数据时效性"
                ),
            ],
        )
    )

    transport = frames["transport_stations"]
    reports.append(
        checker.run_all(
            transport,
            dataset="transport_stations",
            data_source="FIXTURE",
            rules=[
                lambda: checker.check_completeness(
                    transport,
                    _required(TRANSPORT_FIELD_SPECS),
                    "DQ-C-030",
                    "交通站点必填字段完整性",
                ),
                lambda: checker.check_uniqueness(
                    transport, ["station_key"], "DQ-U-030", "交通站点键唯一性"
                ),
                lambda: checker.check_domain(
                    transport,
                    "station_type",
                    ["地铁", "公交", "停车场"],
                    "DQ-V-030",
                    "交通设施类型取值域",
                ),
                lambda: checker.check_positive(
                    transport, "daily_passenger_flow", "DQ-V-031", "日均客流为正"
                ),
                lambda: checker.check_freshness(
                    transport, "snapshot_date", today, "DQ-T-030", "交通数据时效性"
                ),
            ],
        )
    )

    competitors = frames["competitors"]
    reports.append(
        checker.run_all(
            competitors,
            dataset="competitors",
            data_source="FIXTURE",
            rules=[
                lambda: checker.check_completeness(
                    competitors,
                    _required(COMPETITOR_FIELD_SPECS),
                    "DQ-C-040",
                    "竞品必填字段完整性",
                ),
                lambda: checker.check_uniqueness(
                    competitors, ["competitor_key"], "DQ-U-040", "竞品键唯一性"
                ),
                lambda: checker.check_domain(
                    competitors,
                    "brand_type",
                    ["餐饮", "零售", "咖啡", "便利店", "服饰", "健身"],
                    "DQ-V-040",
                    "竞品业态取值域",
                ),
                lambda: checker.check_range(
                    competitors, "rating", 0, 5, "DQ-V-041", "竞品评分范围"
                ),
                lambda: checker.check_freshness(
                    competitors, "snapshot_date", today, "DQ-T-040", "竞品数据时效性"
                ),
            ],
        )
    )

    return reports


#: 数据集与规则集对照（供文档生成与运维查看）
DATASET_RULES: Dict[str, Sequence[str]] = {
    "pois": (
        "DQ-C-001",
        "DQ-C-002",
        "DQ-U-001",
        "DQ-V-001",
        "DQ-V-002",
        "DQ-V-003",
        "DQ-V-004",
        "DQ-V-005",
        "DQ-T-001",
        "DQ-D-001",
    ),
    "population_density": ("DQ-C-010", "DQ-U-010", "DQ-V-010", "DQ-V-011", "DQ-T-010"),
    "rent_samples": ("DQ-C-020", "DQ-U-020", "DQ-V-020", "DQ-V-021", "DQ-T-020"),
    "transport_stations": ("DQ-C-030", "DQ-U-030", "DQ-V-030", "DQ-V-031", "DQ-T-030"),
    "competitors": ("DQ-C-040", "DQ-U-040", "DQ-V-040", "DQ-V-041", "DQ-T-040"),
}
