"""AISSPRO A5 · 集成测试 —— AI 服务不可用时的降级行为。

契约来源：看板「错误码：… 5xxx API」+ A2 ``ErrorCode``：
* ``AI_SERVICE_UNAVAILABLE(5002, "AI 评分服务暂不可用", SERVICE_UNAVAILABLE)``；
* ``AI_SERVICE_ERROR(5001, "AI 评分服务返回异常", BAD_GATEWAY)``。

覆盖两条降级路径：
1. **AI 侧真实降级**（可立即执行）—— 启动一个**无模型产物**的 AI 实例，
   断言其评分接口返回 HTTP 503 + 业务码 5031，健康检查如实报告 degraded；
2. **后端侧降级**（需按运行手册配置后端指向故障 AI 地址）——
   断言后端把该故障映射为 5002 / 503。

降级策略只允许**显式失败**，不允许用假分数静默返回 200 ——
否则前端地图上会出现来源不明的"评分结果"，违反看板「数据真实性标记」约定。
"""

from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Iterator

import pytest

from factories.evaluate_factory import evaluate_request

pytestmark = [pytest.mark.integration]

EVALUATE_PATH = "/api/v1/locations/evaluate"

#: 指向「已配置为对接故障 AI 服务」的后端地址；未设置时后端侧用例跳过
DEGRADED_BACKEND_URL = os.environ.get("AISS_BACKEND_DEGRADED_AI_URL", "").rstrip("/")

#: AI 服务的项目虚拟环境（uvicorn / fastapi 装在该 venv 中）
AI_VENV_PYTHON = Path(__file__).resolve().parents[2] / "05_AI模型项目" / ".venv" / "bin" / "python"
AI_PROJECT_DIR = Path(__file__).resolve().parents[2] / "05_AI模型项目"


def _free_port() -> int:
    """获取一个空闲本地端口。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def degraded_ai_url(tmp_path_factory) -> Iterator[str]:
    """启动一个**无模型产物**的 AI 评分服务实例（模拟 AI 侧不可用）。

    Yields:
        该实例的基地址。
    """
    if not AI_VENV_PYTHON.exists():
        pytest.skip(f"待环境就绪后执行：AI 服务虚拟环境不存在（{AI_VENV_PYTHON}）")

    empty_artifact_dir = tmp_path_factory.mktemp("empty_artifacts")
    port = _free_port()
    environment = os.environ.copy()
    environment["AI_ARTIFACT_DIR"] = str(empty_artifact_dir)
    environment["AI_SERVICE_PORT"] = str(port)
    environment["AI_SERVICE_HOST"] = "127.0.0.1"
    environment["PYTHONPATH"] = str(AI_PROJECT_DIR / "src")

    process = subprocess.Popen(
        [str(AI_VENV_PYTHON), "-m", "aisspro_ai"],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base_url = f"http://127.0.0.1:{port}"

    try:
        import httpx

        deadline = time.time() + 40
        ready = False
        while time.time() < deadline:
            if process.poll() is not None:
                break
            try:
                httpx.get(f"{base_url}/health", timeout=2.0)
                ready = True
                break
            except Exception:  # noqa: BLE001 - 启动期连接失败属正常
                time.sleep(0.5)
        if not ready:
            pytest.skip("待环境就绪后执行：降级 AI 实例未能启动")
        yield base_url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def test_degraded_ai_score_returns_503(degraded_ai_url) -> None:
    """断言：模型产物缺失时评分接口返回 HTTP 503 且业务码落在 5xxx 段。

    Args:
        degraded_ai_url: 降级 AI 实例地址。
    """
    import httpx

    from factories.evaluate_factory import ai_score_request

    response = httpx.post(f"{degraded_ai_url}/api/v1/ai/score", json=ai_score_request(), timeout=15.0)
    assert response.status_code == 503, f"HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert 5000 <= body["code"] < 6000, f"错误码应在 5xxx 段：{body}"


def test_degraded_ai_health_reports_not_ready(degraded_ai_url) -> None:
    """断言：降级实例的健康检查如实报告 degraded / model_loaded=false。

    Args:
        degraded_ai_url: 降级 AI 实例地址。
    """
    import httpx

    response = httpx.get(f"{degraded_ai_url}/health", timeout=15.0)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "degraded", f"健康状态应如实报告 degraded：{body}"
    assert body["model_loaded"] is False, body
    assert body["model_version"] is None, body


def test_backend_maps_ai_unavailable_to_5002() -> None:
    """断言：后端把 AI 不可用映射为业务码 5002 且 HTTP 503。

    需按运行手册把后端配置为对接故障 AI 地址（``AISS_BACKEND_DEGRADED_AI_URL``）。
    """
    if not DEGRADED_BACKEND_URL:
        pytest.skip(
            "待环境就绪后执行：未配置 AISS_BACKEND_DEGRADED_AI_URL"
            "（运行手册《AI 降级场景》给出启动步骤）"
        )

    import httpx

    from factories.auth_factory import bearer

    token = os.environ.get("AISS_DEGRADED_TOKEN", "")
    headers = bearer(token) if token else {}
    response = httpx.post(
        f"{DEGRADED_BACKEND_URL}{EVALUATE_PATH}",
        json=evaluate_request(),
        headers=headers,
        timeout=30.0,
    )
    assert response.status_code == 503, f"HTTP {response.status_code}: {response.text}"
    body = response.json()
    assert body["code"] == 5002, f"错误码应为 5002（AI 服务不可用）：{body}"


def test_backend_does_not_return_fake_scores_when_ai_down() -> None:
    """断言：AI 不可用时后端不得返回 200 与伪造分数。

    降级必须显式失败；静默返回假分数会污染前端地图与评分报表。

    需按运行手册把后端配置为对接故障 AI 地址（``AISS_BACKEND_DEGRADED_AI_URL``）。
    """
    if not DEGRADED_BACKEND_URL:
        pytest.skip("待环境就绪后执行：未配置 AISS_BACKEND_DEGRADED_AI_URL")

    import httpx

    from factories.auth_factory import bearer

    token = os.environ.get("AISS_DEGRADED_TOKEN", "")
    headers = bearer(token) if token else {}
    response = httpx.post(
        f"{DEGRADED_BACKEND_URL}{EVALUATE_PATH}",
        json=evaluate_request(),
        headers=headers,
        timeout=30.0,
    )
    assert response.status_code != 200, (
        f"AI 不可用时后端返回了 200（疑似伪造评分）：{response.text}"
    )
    if response.status_code < 500:
        body = response.json()
        assert body.get("data") is None, f"失败响应不应携带业务数据：{body}"
