"""AISSPRO A5 · Locust 压测脚本（评审问题 11 场景 S2）。

与 ``test_performance_sla.py`` 的 pytest 实现等价，供 CI 做持续压测与
生成 HTML 报告。两者共用同一组阈值口径。

用法::

    pip install locust
    locust -f performance/locustfile.py --host http://localhost:8080 \\
          -u 100 -r 20 -T 5m --headless -o reports/performance/locust_report.html

**前置条件**：后端以隔离库启动、限流阈值调高（见 ``performance/scenarios.md``）。
"""

from __future__ import annotations

import os
import random

from locust import HttpUser, between, events, task

#: 被测后端
BASE_URL = os.environ.get("AISS_BASE_URL", "http://localhost:8080")

#: 测试账号（由运行手册注入后端 AUTH_USERS）
TEST_USERNAME = os.environ.get("AISS_TEST_USER", "qa_tester")
TEST_PASSWORD = os.environ.get("AISS_TEST_PASSWORD", "Qa@Test2026")

#: 评估半径轮转集合（覆盖 500m / 1km / 3km）
RADII = (500, 1000, 3000)

#: 品牌业态（冻结枚举 6 值）
BRAND_TYPES = ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")

#: 默认权重
DEFAULT_WEIGHTS = {
    "traffic": 0.3,
    "population": 0.2,
    "rent": 0.2,
    "competition": 0.2,
    "visibility": 0.1,
}


class EvaluateUser(HttpUser):
    """选址评估用户：登录后持续发起评估请求。"""

    # 登录一次即可复用令牌
    wait_time = between(1, 3)
    token = ""

    def on_start(self) -> None:
        """登录并缓存令牌。"""
        response = self.client.post(
            "/api/v1/auth/login",
            json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
            name="POST /api/v1/auth/login",
        )
        if response.status_code == 200:
            self.token = (response.json().get("data") or {}).get("token", "")

    @task
    def evaluate(self) -> None:
        """发起一次选址评估。"""
        payload = {
            "brand_type": random.choice(BRAND_TYPES),
            "longitude": 121.4737,
            "latitude": 31.2304,
            "radius_m": random.choice(RADII),
            "budget_per_sqm": random.choice([600, 800, 1000, 1200]),
            "weights": dict(DEFAULT_WEIGHTS),
        }
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        self.client.post(
            "/api/v1/locations/evaluate",
            json=payload,
            headers=headers,
            name="POST /api/v1/locations/evaluate",
        )


@events.test_start.add_listener
def _on_test_start(environment, **kwargs) -> None:
    """压测开始时打印关键前置条件，便于核对阈值配置。"""
    print(
        f"[AISS-PERF] 目标 {environment.host} | "
        f"限流阈值请确认后端 RATE_LIMIT_REQUESTS_PER_MINUTE 已调高，"
        f"否则 3003 会混入耗时统计"
    )
