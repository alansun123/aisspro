"""AISSPRO A5 · 性能基线公共夹具。

性能测试的两条硬约束：
1. **必须打到隔离库** —— 压测会写入 ``locations`` / ``location_scores``，
   因此后端必须以 ``POSTGRES_DB=aisspro_qa_test`` 启动（见运行手册）。
2. **不得污染开发库** —— 用例只向隔离库写入，压测结束后销毁。

若后端未连接隔离库，性能用例直接跳过，避免把压测数据写进开发库。
"""

from __future__ import annotations

import os

import pytest

from qa_env import BACKEND_URL, DB_NAME

#: **后端实际连接**的数据库名（与 QA 侧隔离库 ``DB_NAME`` 不是同一个概念）。
#: 压测守卫必须据此判断，避免「QA 库是隔离的、但后端连着开发库」这种假安全。
BACKEND_DB_NAME = os.environ.get("AISS_BACKEND_DB_NAME", DB_NAME)

#: 允许的性能阈值（可用环境变量覆盖）
#: 说明：≤5s 为合同 / 看板硬性指标；并发与批量的其余阈值为 QA 提案，
#: 需 Chief 批准后固化（见 performance/scenarios.md）。
SLA_SINGLE_SECONDS = float(os.environ.get("AISS_SLA_SINGLE_SECONDS", "5.0"))
SLA_CONCURRENT_ERROR_RATE = float(os.environ.get("AISS_SLA_CONCURRENT_ERROR_RATE", "0.01"))
SLA_CONCURRENT_P95_SECONDS = float(os.environ.get("AISS_SLA_CONCURRENT_P95_SECONDS", "15.0"))

#: 场景参数
CONCURRENT_USERS = int(os.environ.get("AISS_PERF_CONCURRENT_USERS", "100"))
ITERATIONS_PER_USER = int(os.environ.get("AISS_PERF_ITERATIONS_PER_USER", "5"))
BATCH_POI_COUNT = int(os.environ.get("AISS_PERF_BATCH_POI_COUNT", "1000"))


@pytest.fixture(scope="session")
def sla_single_seconds() -> float:
    """单次选址评估的 SLA（秒）。"""
    return SLA_SINGLE_SECONDS


@pytest.fixture(scope="session")
def sla_concurrent_error_rate() -> float:
    """并发场景允许的最大错误率。"""
    return SLA_CONCURRENT_ERROR_RATE


@pytest.fixture(scope="session")
def sla_concurrent_p95_seconds() -> float:
    """并发场景允许的 p95 响应时间（秒）。"""
    return SLA_CONCURRENT_P95_SECONDS


@pytest.fixture(scope="session")
def concurrent_users() -> int:
    """并发用户数。"""
    return CONCURRENT_USERS


@pytest.fixture(scope="session")
def iterations_per_user() -> int:
    """每个并发用户的请求次数。"""
    return ITERATIONS_PER_USER


@pytest.fixture(scope="session")
def batch_poi_count() -> int:
    """批量场景的 POI 数量。"""
    return BATCH_POI_COUNT


@pytest.fixture(scope="session")
def backend_uses_isolated_db() -> bool:
    """后端是否连接在隔离测试库上。

    压测会写库；若后端连的是开发库 ``aisspro``，则跳过压测，
    避免把压测数据写进开发环境。

    **口径说明**：``DB_NAME`` 是 QA 侧隔离库名（契约用例用），**不等于**后端实际连的库。
    因此另设 ``AISS_BACKEND_DB_NAME`` 显式声明**后端**连的是哪个库；
    未声明时保守按「后端连的就是 QA 隔离库」处理（与运行手册的约定一致）。
    """
    return BACKEND_DB_NAME != "aisspro"


@pytest.fixture()
def require_isolated_backend(backend_uses_isolated_db: bool) -> None:
    """要求后端连接隔离测试库，否则跳过压测。"""
    if not backend_uses_isolated_db:
        pytest.skip(
            f"待环境就绪后执行：后端未连接隔离测试库（{BACKEND_DB_NAME}），"
            f"压测会污染开发库，已跳过。请以 POSTGRES_DB={BACKEND_DB_NAME} 重启后端"
        )
