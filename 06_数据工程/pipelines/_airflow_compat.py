"""Airflow 兼容层。

本迭代的交付环境 **未安装 Apache Airflow**（见看板「待产品负责人决策事项」），
但 DAG 定义必须 **可导入、可单元测试**。因此这里提供一层薄兼容：

* 装了 Airflow —— 直接使用真实 ``DAG`` / ``PythonOperator``；
* 没装 Airflow —— 使用行为等价的轻量替身（stub），使 DAG 结构、调度参数、
  任务依赖与任务函数都能在 CI / 本机直接测试。

替身只用于 **测试与静态校验**，不会在生产调度环境生效。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

__all__ = [
    "AIRFLOW_AVAILABLE",
    "DAG",
    "PythonOperator",
    "days_ago",
    "make_dag",
]


def _build_stubs() -> Dict[str, Any]:
    """构造 Airflow 替身类。"""
    from datetime import datetime

    class _BaseOperator:
        """最小可用的 Operator 替身。"""

        def __init__(
            self,
            task_id: str,
            python_callable: Optional[Callable[..., Any]] = None,
            op_kwargs: Optional[Dict[str, Any]] = None,
            dag: Any = None,
            **kwargs: Any,
        ) -> None:
            self.task_id = task_id
            self.python_callable = python_callable
            self.op_kwargs = dict(op_kwargs or {})
            self.downstream_task_ids: List[str] = []
            self.upstream_task_ids: List[str] = []
            self.dag = dag
            self.extra_kwargs = kwargs
            if dag is not None:
                dag.add_task(self)

        def set_downstream(self, task: Any) -> None:
            """设置下游任务。"""
            for item in task if isinstance(task, (list, tuple)) else [task]:
                if self.task_id not in item.upstream_task_ids:
                    item.upstream_task_ids.append(self.task_id)
                if item.task_id not in self.downstream_task_ids:
                    self.downstream_task_ids.append(item.task_id)

        def set_upstream(self, task: Any) -> None:
            """设置上游任务。"""
            for item in task if isinstance(task, (list, tuple)) else [task]:
                if item.task_id not in self.upstream_task_ids:
                    self.upstream_task_ids.append(item.task_id)
                if self.task_id not in item.downstream_task_ids:
                    item.downstream_task_ids.append(item.task_id)

        def __rshift__(self, other: Any) -> Any:
            self.set_downstream(other)
            return other

        def __lshift__(self, other: Any) -> Any:
            self.set_upstream(other)
            return other

    class DAG:  # noqa: N801 - 与 Airflow 同名，保持调用方一致
        """最小可用的 DAG 替身。"""

        def __init__(
            self,
            dag_id: str,
            schedule: Any = None,
            schedule_interval: Any = None,
            start_date: Any = None,
            catchup: bool = True,
            default_args: Optional[Dict[str, Any]] = None,
            tags: Optional[List[str]] = None,
            description: str = "",
            **kwargs: Any,
        ) -> None:
            self.dag_id = dag_id
            self.schedule = schedule if schedule is not None else schedule_interval
            self.schedule_interval = self.schedule
            self.start_date = start_date or datetime(2026, 12, 5)
            self.catchup = catchup
            self.default_args = dict(default_args or {})
            self.tags = list(tags or [])
            self.description = description
            self.tasks: List[Any] = []
            self.extra_kwargs = kwargs

        def add_task(self, task: Any) -> None:
            """登记任务。"""
            if task not in self.tasks:
                self.tasks.append(task)

    class PythonOperator(_BaseOperator):
        """最小可用的 PythonOperator 替身。"""

    def days_ago(days: int) -> Any:
        """返回 N 天前的 datetime。"""
        from datetime import timedelta

        return datetime.now() - timedelta(days=days)

    return {"DAG": DAG, "PythonOperator": PythonOperator, "days_ago": days_ago}


try:  # pragma: no cover - 取决于运行环境是否安装 Airflow
    from airflow import DAG  # type: ignore
    from airflow.operators.python import PythonOperator  # type: ignore
    from airflow.utils.dates import days_ago  # type: ignore

    AIRFLOW_AVAILABLE = True
except ImportError:  # pragma: no cover - 无 Airflow 环境
    _STUBS = _build_stubs()
    DAG = _STUBS["DAG"]
    PythonOperator = _STUBS["PythonOperator"]
    days_ago = _STUBS["days_ago"]
    AIRFLOW_AVAILABLE = False


def make_dag(dag_id: str, schedule: Any = None, **kwargs: Any) -> Any:
    """创建 DAG，兼容 Airflow 新旧版本的 ``schedule`` 参数名。

    Args:
        dag_id: DAG 标识。
        schedule: 调度表达式。
        **kwargs: 其余 DAG 参数。

    Returns:
        DAG 实例（真实 Airflow 或替身）。
    """
    try:
        return DAG(dag_id=dag_id, schedule=schedule, **kwargs)
    except TypeError:  # pragma: no cover - 仅旧版 Airflow 触发
        return DAG(dag_id=dag_id, schedule_interval=schedule, **kwargs)
