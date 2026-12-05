"""Airflow 管道包。

* ``poi_data_pipeline`` —— 多源数据采集与入库 DAG（每日 02:00，增量，catchup=False）
* ``tasks`` —— DAG 任务实现（纯 Python，可脱离 Airflow 单元测试）
* ``_airflow_compat`` —— 无 Airflow 环境下的兼容层
"""

__all__ = ["tasks"]
