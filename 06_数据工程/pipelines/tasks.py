"""Airflow 任务实现（管道业务逻辑）。

所有任务函数均为 **纯 Python 可调用对象**，不依赖 Airflow 运行时即可单元测试。
Airflow 只负责调度与依赖编排（见 ``pipelines/poi_data_pipeline.py``）。

增量策略
--------
任务从 Airflow 上下文读取 ``data_interval_start`` 作为增量起点，
按 ``snapshot_date >= 增量起点`` 过滤；入库层以自然键 upsert，
因此 **重复执行不会产生重复数据**（幂等）。
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import get_settings
from src.fixtures.generator import generate_all
from src.quality.datasets import build_reports
from src.sources.base import build_registry

__all__ = [
    "check_sources",
    "ensure_fixtures",
    "extract_poi",
    "extract_population",
    "extract_transport",
    "extract_competitor",
    "load_postgis",
    "quality_check",
    "publish_report",
    "staging_dir",
]

LOGGER = logging.getLogger(__name__)

#: 采集中心（上海人民广场，与看板接口示例一致）
CENTER_LONGITUDE = 121.4737
CENTER_LATITUDE = 31.2304
#: POI 采集半径（米）
COLLECT_RADIUS_M = 3000


def staging_dir() -> Path:
    """返回中间数据目录（``data/staging``）。"""
    settings = get_settings()
    path = settings.data_dir / "staging"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _incremental_start(context: Dict[str, Any]) -> Optional[date]:
    """从 Airflow 上下文解析增量起点日期。"""
    value = context.get("data_interval_start") or context.get("since")
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.fromisoformat(str(value)).date()
    except ValueError:
        return None


def _filter_incremental(
    records: List[Dict[str, Any]], since: Optional[date]
) -> List[Dict[str, Any]]:
    """按 ``snapshot_date`` 做增量过滤。"""
    if since is None:
        return records
    kept = []
    for record in records:
        stamp = record.get("snapshot_date")
        try:
            record_date = datetime.strptime(str(stamp), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            kept.append(record)
            continue
        if record_date >= since:
            kept.append(record)
    return kept


def _write_staging(name: str, payload: Dict[str, Any]) -> str:
    """写出中间数据文件。

    Args:
        name: 文件名（不含扩展名）。
        payload: 负载字典。

    Returns:
        文件路径。
    """
    path = staging_dir() / f"{name}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def check_sources(**context: Any) -> Dict[str, Any]:
    """检查各数据源可用性（密钥是否配置）。

    Args:
        **context: Airflow 上下文（本任务不使用）。

    Returns:
        数据源状态字典。
    """
    registry = build_registry()
    statuses = {
        status.key: {
            "data_source": status.data_source,
            "available": status.available,
            "env_configured": status.env_configured,
            "reason": status.reason,
        }
        for status in registry.statuses()
    }
    live = [key for key, value in statuses.items() if value["data_source"] == "LIVE"]
    if live:
        LOGGER.info("LIVE 数据源: %s", ", ".join(live))
    else:
        LOGGER.warning("未配置任何外部数据源密钥，全部回退 FIXTURE（合成数据）")
    return statuses


def ensure_fixtures(**context: Any) -> str:
    """确保合成数据（fixture）已生成。

    Args:
        **context: Airflow 上下文（本任务不使用）。

    Returns:
        fixture 目录路径。
    """
    settings = get_settings()
    manifest_path = settings.fixture_dir / "manifest.json"
    if not manifest_path.is_file():
        LOGGER.info("fixture 缺失，开始生成合成数据（seed=%s）", settings.fixture_seed)
        generate_all(settings.fixture_dir, seed=settings.fixture_seed)
    return str(settings.fixture_dir)


def extract_poi(**context: Any) -> str:
    """采集 POI（高德 + 百度）。"""
    registry = build_registry()
    records: List[Dict[str, Any]] = []
    for key in ("amap_poi", "baidu_poi"):
        adapter = registry.get(key)
        records.extend(
            adapter.fetch_normalized(
                longitude=CENTER_LONGITUDE,
                latitude=CENTER_LATITUDE,
                radius_m=COLLECT_RADIUS_M,
            )
        )
    since = _incremental_start(context)
    records = _filter_incremental(records, since)
    LOGGER.info("POI 采集完成: %s 条（增量起点=%s）", len(records), since)
    return _write_staging(
        "pois",
        {
            "dataset": "pois",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "incremental_since": since.isoformat() if since else None,
            "count": len(records),
            "records": records,
        },
    )


def extract_population(**context: Any) -> str:
    """采集人口密度数据。"""
    registry = build_registry()
    adapter = registry.get("nbs_population")
    records = adapter.fetch_normalized()
    since = _incremental_start(context)
    records = _filter_incremental(records, since)
    LOGGER.info("人口数据采集完成: %s 条", len(records))
    return _write_staging(
        "population_density",
        {
            "dataset": "population_density",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(records),
            "records": records,
        },
    )


def extract_transport(**context: Any) -> str:
    """采集交通站点数据。"""
    registry = build_registry()
    adapter = registry.get("transport")
    records = adapter.fetch_normalized(
        longitude=CENTER_LONGITUDE,
        latitude=CENTER_LATITUDE,
        radius_m=COLLECT_RADIUS_M,
    )
    since = _incremental_start(context)
    records = _filter_incremental(records, since)
    LOGGER.info("交通数据采集完成: %s 条", len(records))
    return _write_staging(
        "transport_stations",
        {
            "dataset": "transport_stations",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(records),
            "records": records,
        },
    )


def extract_competitor(**context: Any) -> str:
    """采集竞品门店数据。"""
    registry = build_registry()
    adapter = registry.get("competitor")
    records = adapter.fetch_normalized(
        longitude=CENTER_LONGITUDE,
        latitude=CENTER_LATITUDE,
        radius_m=COLLECT_RADIUS_M,
    )
    since = _incremental_start(context)
    records = _filter_incremental(records, since)
    LOGGER.info("竞品数据采集完成: %s 条", len(records))
    return _write_staging(
        "competitors",
        {
            "dataset": "competitors",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(records),
            "records": records,
        },
    )


def load_postgis(**context: Any) -> Dict[str, Any]:
    """写入 PostGIS（DDL 幂等 + 增量 upsert）。

    Args:
        **context: Airflow 上下文（本任务不使用）。

    Returns:
        入库统计。

    Raises:
        Exception: 数据库不可用或写入失败（管道应显式失败，不静默吞错）。
    """
    from src.storage.postgis import PostgisLoader

    settings = get_settings()
    loader = PostgisLoader(dsn=settings.database_url, schema=settings.postgis_schema)
    with loader:
        loader.apply_ddl(settings.ddl_dir)
        stats = loader.load_fixtures(settings.fixture_dir)
        counts = loader.count_rows()
    LOGGER.info("入库完成: %s", stats)
    return {"imported": stats, "table_counts": counts}


def quality_check(**context: Any) -> Dict[str, Any]:
    """执行数据质量校验并输出报告（US-016）。

    Args:
        **context: Airflow 上下文（本任务不使用）。

    Returns:
        质量报告摘要。

    Raises:
        RuntimeError: 存在未通过的 HIGH 级规则。
    """
    settings = get_settings()
    reports = build_reports(settings.fixture_dir)
    output_dir = settings.data_dir / "quality"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "quality_report.md").write_text(
        "\n\n".join(report.to_markdown() for report in reports), encoding="utf-8"
    )
    (output_dir / "quality_report.json").write_text(
        json.dumps(
            {"datasets": [report.to_dict() for report in reports]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    summary = {
        "datasets": [report.to_dict() for report in reports],
        "all_passed": all(report.passed for report in reports),
    }
    if not summary["all_passed"]:
        raise RuntimeError(
            "数据质量校验未通过，存在 HIGH 级问题，详见 data/quality/quality_report.md"
        )
    LOGGER.info("数据质量校验通过：%s 个数据集", len(reports))
    return summary


def publish_report(**context: Any) -> str:
    """生成管道运行摘要（供运维查看 / 交付材料引用）。

    Args:
        **context: Airflow 上下文（本任务不使用）。

    Returns:
        摘要文件路径。
    """
    settings = get_settings()
    registry = build_registry()
    lines = [
        "# 数据管道运行摘要",
        "",
        f"- 运行时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 随机种子：{settings.fixture_seed}",
        f"- 数据目录：{settings.fixture_dir}",
        "",
        "## 数据源状态",
        "",
        "| 数据源 | 密钥变量 | 模式 | 状态 |",
        "|---|---|---|---|",
    ]
    for status in registry.statuses():
        mode = "LIVE（真实 API）" if status.data_source == "LIVE" else "FIXTURE（合成数据）"
        lines.append(
            f"| {status.display_name} | `{status.env_var or '-'}` | {mode} | {status.reason} |"
        )
    lines.extend(
        [
            "",
            "> 当前迭代未提供外部 API Key，全部产出为 **SYNTHETIC DATA（合成数据）**。",
            "",
        ]
    )
    path = staging_dir() / "pipeline_summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def _default_incremental_window(days: int = 1) -> timedelta:
    """返回默认增量窗口（供调度参数引用）。"""
    return timedelta(days=days)
