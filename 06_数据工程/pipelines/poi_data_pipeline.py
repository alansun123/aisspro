"""Airflow DAG：多源数据采集与入库管道。

调度约定
--------
* **每日 02:00** 执行（cron ``0 2 * * *``，时区 UTC+8 由部署环境配置）。
* ``catchup=False``：不补跑历史，节省资源。
* 增量：以 ``data_interval_start`` 作为增量起点，入库层自然键 upsert，重复执行幂等。

任务依赖
--------
::

    check_sources -> ensure_fixtures -> extract_poi      -> load_postgis
                                   -> extract_population -> load_postgis
                                   -> extract_transport  -> load_postgis
                                   -> extract_competitor -> load_postgis

    load_postgis -> quality_check -> publish_report

.. note::
   本迭代环境 **未安装 Airflow**。通过 ``pipelines/_airflow_compat.py`` 的兼容层，
   本 DAG 在无 Airflow 环境下依然 **可导入、可单元测试**（见 ``tests/test_dag.py``）。
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from pipelines import tasks  # noqa: E402
from pipelines._airflow_compat import PythonOperator, make_dag  # noqa: E402

__all__ = ["dag", "DAG_ID", "SCHEDULE"]

#: DAG 标识
DAG_ID = "poi_data_pipeline"
#: 调度表达式：每日 02:00
SCHEDULE = "0 2 * * *"
#: 起始时间（本地时间），配合 catchup=False 只跑未来调度
START_DATE = datetime(2026, 12, 5, 2, 0, tzinfo=timezone(timedelta(hours=8)))

#: 通用默认参数
DEFAULT_ARGS = {
    "owner": "data-engineer",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

dag = make_dag(
    dag_id=DAG_ID,
    schedule=SCHEDULE,
    start_date=START_DATE,
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["aisspro", "data", "poi", "etl", "postgis", "fixture"],
    description="AISSPRO 多源数据采集与 PostGIS 入库管道（每日 02:00，增量，catchup=False）",
)

# ----------------------------------------------------------------------
# 1. 检查数据源（密钥是否配置）
# ----------------------------------------------------------------------
check_sources = PythonOperator(
    task_id="check_sources",
    python_callable=tasks.check_sources,
    op_kwargs={},
    dag=dag,
)

# ----------------------------------------------------------------------
# 2. 确保合成数据就绪（fixture 缺失时自动生成）
# ----------------------------------------------------------------------
ensure_fixtures = PythonOperator(
    task_id="ensure_fixtures",
    python_callable=tasks.ensure_fixtures,
    op_kwargs={},
    dag=dag,
)

# ----------------------------------------------------------------------
# 3. 采集任务（相互独立，并行执行）
# ----------------------------------------------------------------------
extract_poi = PythonOperator(
    task_id="extract_poi",
    python_callable=tasks.extract_poi,
    op_kwargs={},
    dag=dag,
)

extract_population = PythonOperator(
    task_id="extract_population",
    python_callable=tasks.extract_population,
    op_kwargs={},
    dag=dag,
)

extract_transport = PythonOperator(
    task_id="extract_transport",
    python_callable=tasks.extract_transport,
    op_kwargs={},
    dag=dag,
)

extract_competitor = PythonOperator(
    task_id="extract_competitor",
    python_callable=tasks.extract_competitor,
    op_kwargs={},
    dag=dag,
)

# ----------------------------------------------------------------------
# 4. 入库（幂等 upsert）
# ----------------------------------------------------------------------
load_postgis = PythonOperator(
    task_id="load_postgis",
    python_callable=tasks.load_postgis,
    op_kwargs={},
    dag=dag,
)

# ----------------------------------------------------------------------
# 5. 质量校验 + 摘要发布
# ----------------------------------------------------------------------
quality_check = PythonOperator(
    task_id="quality_check",
    python_callable=tasks.quality_check,
    op_kwargs={},
    dag=dag,
)

publish_report = PythonOperator(
    task_id="publish_report",
    python_callable=tasks.publish_report,
    op_kwargs={},
    dag=dag,
)

# ----------------------------------------------------------------------
# 依赖编排
# ----------------------------------------------------------------------
check_sources >> ensure_fixtures
ensure_fixtures >> extract_poi
ensure_fixtures >> extract_population
ensure_fixtures >> extract_transport
ensure_fixtures >> extract_competitor
extract_poi >> load_postgis
extract_population >> load_postgis
extract_transport >> load_postgis
extract_competitor >> load_postgis
load_postgis >> quality_check
quality_check >> publish_report
