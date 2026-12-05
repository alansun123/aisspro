"""Airflow DAG 单元测试（无 Airflow 环境亦可运行）。"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipelines import poi_data_pipeline as pipeline  # noqa: E402
from pipelines import tasks  # noqa: E402

EXPECTED_TASKS = {
    "check_sources",
    "ensure_fixtures",
    "extract_poi",
    "extract_population",
    "extract_transport",
    "extract_competitor",
    "load_postgis",
    "quality_check",
    "publish_report",
}

EXPECTED_EDGES = {
    ("check_sources", "ensure_fixtures"),
    ("ensure_fixtures", "extract_poi"),
    ("ensure_fixtures", "extract_population"),
    ("ensure_fixtures", "extract_transport"),
    ("ensure_fixtures", "extract_competitor"),
    ("extract_poi", "load_postgis"),
    ("extract_population", "load_postgis"),
    ("extract_transport", "load_postgis"),
    ("extract_competitor", "load_postgis"),
    ("load_postgis", "quality_check"),
    ("quality_check", "publish_report"),
}


def test_dag_is_importable_without_airflow() -> None:
    """本机未安装 Airflow，DAG 仍必须可导入（兼容层生效）。"""
    assert pipeline.dag is not None
    assert pipeline.dag.dag_id == "poi_data_pipeline"


def test_schedule_is_daily_two_am() -> None:
    """调度：每日 02:00（cron 0 2 * * *）。"""
    assert pipeline.SCHEDULE == "0 2 * * *"
    assert pipeline.dag.schedule == "0 2 * * *"


def test_catchup_is_disabled() -> None:
    """catchup 必须为 False，不补跑历史。"""
    assert pipeline.dag.catchup is False


def test_default_args_include_retry_policy() -> None:
    """默认参数应包含重试策略与负责人。"""
    assert pipeline.dag.default_args["retries"] == 2
    assert pipeline.dag.default_args["owner"] == "data-engineer"


def test_all_tasks_present() -> None:
    """DAG 应包含 9 个任务。"""
    task_ids = {task.task_id for task in pipeline.dag.tasks}
    assert task_ids == EXPECTED_TASKS


def test_task_dependencies() -> None:
    """任务依赖关系应与设计一致。"""
    edges = set()
    for task in pipeline.dag.tasks:
        for downstream in task.downstream_task_ids:
            edges.add((task.task_id, downstream))
    assert edges == EXPECTED_EDGES


def test_task_callables_are_callable_and_local() -> None:
    """每个任务的可调用对象必须是 pipelines.tasks 中的函数（可单测）。"""
    for task in pipeline.dag.tasks:
        assert callable(task.python_callable)
        assert task.python_callable.__module__ == "pipelines.tasks"


def test_tasks_module_functions_exist() -> None:
    """任务实现函数应齐备。"""
    for name in EXPECTED_TASKS:
        assert hasattr(tasks, name), name


def test_check_sources_task_returns_status(monkeypatch) -> None:
    """check_sources 任务应返回各数据源模式。"""
    monkeypatch.delenv("AMAP_API_KEY", raising=False)
    statuses = tasks.check_sources()
    assert set(statuses) >= {"amap_poi", "baidu_poi", "nbs_population", "transport", "competitor"}
    for value in statuses.values():
        assert value["data_source"] in ("LIVE", "FIXTURE")


def test_extract_task_writes_staging(fixture_dir: Path) -> None:
    """采集任务应写出中间数据文件。"""
    path = tasks.extract_poi()
    assert Path(path).is_file()


def test_incremental_filter_keeps_recent_records() -> None:
    """增量过滤：仅保留快照日期 >= 增量的记录。"""
    from datetime import date

    records = [
        {"snapshot_date": "2026-12-05"},
        {"snapshot_date": "2026-11-01"},
        {"snapshot_date": ""},
    ]
    kept = tasks._filter_incremental(records, date(2026, 12, 1))
    assert len(kept) == 2
    assert all(record["snapshot_date"] != "2026-11-01" for record in kept)


def test_quality_check_task_passes(fixture_dir: Path) -> None:
    """质量校验任务在合成数据上应通过。"""
    summary = tasks.quality_check()
    assert summary["all_passed"] is True
    assert summary["datasets"]
