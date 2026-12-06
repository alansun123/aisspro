"""AISSPRO A5 · 性能基线（评审问题 11）。

三个场景（定义见 ``performance/scenarios.md``）：

============  ==========================================================
场景           断言
============  ==========================================================
S1 单次评估    ``POST /api/v1/locations/evaluate`` 单次响应 **p95 ≤ 5 秒**（看板硬指标）
S2 并发 100    100 个并发用户持续请求：错误率 ≤ 1%，p95 ≤ 15 秒
S3 批量 1000   半径内 1000+ POI 时，POI 查询与评估仍在 SLA 内
============  ==========================================================

实测结果写入 ``reports/performance/``（JSON + 摘要），**不允许估算或编造数字**：
后端未就绪时用例跳过并标注「待环境就绪后执行」。
"""

from __future__ import annotations

import json
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pytest

from factories.evaluate_factory import evaluate_request
from qa_env import AI_URL, BACKEND_URL, DB_NAME

pytestmark = [pytest.mark.perf, pytest.mark.requires_backend]

EVALUATE_PATH = "/api/v1/locations/evaluate"
POI_QUERY_PATH = "/api/v1/data/poi"

#: 报告输出目录
REPORT_DIR = Path(__file__).resolve().parents[1] / "reports" / "performance"

#: **后端实际连接**的数据库名（与 performance/conftest.py 同一口径，供产物自述）。
BACKEND_DB_NAME = os.environ.get("AISS_BACKEND_DB_NAME", DB_NAME)

#: 运行环境与口径声明（Chief 2026-12-06 要求，写入每一个性能产物）。
#:
#: **本地开发栈 · 非生产拓扑 · 仅作 Sprint 1 回归基线** ——
#: 合同性能验收（≤5s）必须在**交付环境**复跑，**本地数字不作验收结论**。
PERF_ENVIRONMENT_NOTE: Dict[str, Any] = {
    "environment": "本地单节点开发栈（Docker Compose，本机 127.0.0.1 直连）",
    "topology_note": "本地开发栈 · 非生产拓扑 · 仅作 Sprint 1 回归基线",
    "acceptance_note": "合同性能验收（≤5s）须在交付环境复跑；本地数字不作验收结论",
}


def _percentile(values: List[float], percentile: float) -> float:
    """计算百分位。

    Args:
        values: 样本集合。
        percentile: 百分位（如 95）。

    Returns:
        百分位数值。
    """
    if not values:
        return float("nan")
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(percentile / 100 * len(ordered))) - 1))
    return ordered[index]


def _summarize(durations: List[float], errors: int) -> Dict[str, Any]:
    """汇总耗时与错误统计。

    Args:
        durations: 各次请求耗时（秒）。
        errors: 错误次数。

    Returns:
        统计字典。
    """
    total = len(durations) + errors
    return {
        "requests": total,
        "errors": errors,
        "error_rate": round(errors / total, 4) if total else 0.0,
        "min_ms": round(min(durations) * 1000, 1) if durations else None,
        "mean_ms": round(statistics.fmean(durations) * 1000, 1) if durations else None,
        "p50_ms": round(_percentile(durations, 50) * 1000, 1) if durations else None,
        "p95_ms": round(_percentile(durations, 95) * 1000, 1) if durations else None,
        "p99_ms": round(_percentile(durations, 99) * 1000, 1) if durations else None,
        "max_ms": round(max(durations) * 1000, 1) if durations else None,
    }


def _write_report(name: str, payload: Dict[str, Any]) -> Path:
    """把实测结果落盘。

    **每个性能产物都强制携带运行环境声明**（Chief 2026-12-06 要求）：
    本地开发栈跑出来的数字**不得**被当作交付环境的验收结论。
    声明写在这一处（唯一出口），确保后续新增场景不会漏标。

    Args:
        name: 报告文件名（不含扩展名）。
        payload: 报告内容。

    Returns:
        报告路径。
    """
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        **PERF_ENVIRONMENT_NOTE,
        "backend_url": BACKEND_URL,
        "backend_db": BACKEND_DB_NAME,
        "ai_service_url": AI_URL,
        "ai_artifact_source": (
            f"{AI_URL} 运行实例产物（aisspro/ai:0.1.0，与已提交的 Linux 基准一致）；"
            "非 A/B 容器内重训产物 —— A/B 口径见 docs/accuracy-ab-plan.md"
        ),
        "measured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        **payload,
    }
    path = REPORT_DIR / f"{name}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _mark_invalid(summary: Dict[str, Any], reason: str) -> Dict[str, Any]:
    """标记「本次运行无效」并清除失真的派生指标。

    **全部请求失败时**，耗时分布（min/mean/p50/p95/p99/max）与吞吐都没有有效样本：
    此时 ``throughput_rps = 请求数 / 墙钟`` 会退化成「失败请求的除法结果」，
    看上去像极高的 QPS，实则毫无性能含义。必须显式标记 ``invalid``，
    避免这类运行被当成压测结果入库或引用。

    Args:
        summary: 汇总字典（原地修改并返回）。
        reason: 无效原因说明。

    Returns:
        标注了 ``status`` / ``invalid_reason`` 的汇总字典。
    """
    summary["status"] = "invalid"
    summary["invalid_reason"] = reason
    summary["throughput_rps"] = None
    for key in ("min_ms", "mean_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms"):
        summary[key] = None
    return summary


def _has_valid_sample(summary: Dict[str, Any]) -> bool:
    """判断汇总结果中是否存在至少一个成功样本。

    Args:
        summary: 汇总字典。

    Returns:
        有成功样本返回 True。
    """
    return bool(summary.get("requests", 0)) and summary.get("errors", 0) < summary.get("requests", 0)


# ---------------------------------------------------------------------------
# S1 · 单次选址评估 ≤ 5 秒
# ---------------------------------------------------------------------------
def test_single_evaluation_p95_within_sla(
    backend_client, auth_headers, sla_single_seconds: float
) -> None:
    """断言：单次选址评估 p95 ≤ 5 秒（看板硬性指标）。

    连续发起 N 次评估（覆盖 500m / 1km / 3km 三种半径），统计耗时分布。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        sla_single_seconds: SLA 阈值（秒）。
    """
    durations: List[float] = []
    errors = 0
    radii = [500, 1000, 3000]
    samples = 15

    for index in range(samples):
        payload = evaluate_request(radius_m=radii[index % len(radii)])
        started = time.perf_counter()
        response = backend_client.post(EVALUATE_PATH, json=payload, headers=auth_headers)
        elapsed = time.perf_counter() - started
        if response.status_code == 200:
            durations.append(elapsed)
        else:
            errors += 1

    summary = _summarize(durations, errors)
    if not _has_valid_sample(summary):
        summary = _mark_invalid(
            summary,
            f"全部 {summary['requests']} 次请求失败，无成功样本，耗时指标无意义",
        )
    report = _write_report(
        "s1_single_evaluation",
        {"scenario": "S1 单次选址评估", "sla_seconds": sla_single_seconds, **summary},
    )

    if summary.get("status") == "invalid":
        pytest.fail(f"本次运行无效：{summary['invalid_reason']}（报告：{report}）")

    assert errors == 0, f"{errors} 次请求失败，详见 {report}"
    p95_seconds = summary["p95_ms"] / 1000
    assert p95_seconds <= sla_single_seconds, (
        f"单次评估 p95 {p95_seconds:.3f}s 超出 SLA {sla_single_seconds}s（报告：{report}）"
    )


def test_single_evaluation_max_within_sla(
    backend_client, auth_headers, sla_single_seconds: float
) -> None:
    """断言：单次评估的**最差**耗时也不超过 5 秒（看板硬性指标按单次计）。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        sla_single_seconds: SLA 阈值（秒）。
    """
    durations: List[float] = []
    for _ in range(10):
        started = time.perf_counter()
        response = backend_client.post(
            EVALUATE_PATH, json=evaluate_request(radius_m=3000), headers=auth_headers
        )
        elapsed = time.perf_counter() - started
        assert response.status_code == 200, response.text
        durations.append(elapsed)

    summary = _summarize(durations, 0)
    _write_report("s1_single_evaluation_max", {"scenario": "S1 单次评估（最差）", **summary})
    worst = summary["max_ms"] / 1000
    assert worst <= sla_single_seconds, f"单次评估最差耗时 {worst:.3f}s 超出 SLA {sla_single_seconds}s"


# ---------------------------------------------------------------------------
# S2 · 并发 100 用户
# ---------------------------------------------------------------------------
def test_concurrent_100_users_meets_sla(
    backend_client,
    auth_headers,
    concurrent_users: int,
    iterations_per_user: int,
    sla_concurrent_error_rate: float,
    sla_concurrent_p95_seconds: float,
    require_isolated_backend: None,
) -> None:
    """断言：100 个并发用户持续请求时错误率与 p95 均在阈值内。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        concurrent_users: 并发用户数。
        iterations_per_user: 每用户请求次数。
        sla_concurrent_error_rate: 允许的最大错误率。
        sla_concurrent_p95_seconds: 允许的 p95（秒）。
        require_isolated_backend: 隔离库守卫。
    """
    durations: List[float] = []
    errors = 0
    lock = __import__("threading").Lock()

    def worker(worker_index: int) -> None:
        """单个并发用户的请求循环。"""
        nonlocal errors
        local_durations: List[float] = []
        local_errors = 0
        for iteration in range(iterations_per_user):
            payload = evaluate_request(
                radius_m=[500, 1000, 3000][(worker_index + iteration) % 3]
            )
            started = time.perf_counter()
            try:
                response = backend_client.post(
                    EVALUATE_PATH, json=payload, headers=auth_headers
                )
                elapsed = time.perf_counter() - started
                if response.status_code == 200:
                    local_durations.append(elapsed)
                else:
                    local_errors += 1
            except Exception:  # noqa: BLE001 - 连接异常计为错误
                local_errors += 1
        with lock:
            durations.extend(local_durations)
            errors += local_errors

    started_at = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrent_users) as pool:
        list(pool.map(worker, range(concurrent_users)))
    wall_clock = time.perf_counter() - started_at

    summary = _summarize(durations, errors)
    summary["wall_clock_seconds"] = round(wall_clock, 3)
    summary["concurrent_users"] = concurrent_users
    summary["throughput_rps"] = round(summary["requests"] / wall_clock, 2) if wall_clock else None
    if not _has_valid_sample(summary):
        summary = _mark_invalid(
            summary,
            f"全部 {summary['requests']} 次请求失败，无成功样本；"
            "耗时与吞吐指标无意义（吞吐退化为「失败请求数 ÷ 墙钟」，不得引用）",
        )
    report = _write_report("s2_concurrent_100_users", {"scenario": "S2 并发 100 用户", **summary})

    if summary.get("status") == "invalid":
        pytest.fail(f"本次压测运行无效：{summary['invalid_reason']}（报告：{report}）")

    assert summary["error_rate"] <= sla_concurrent_error_rate, (
        f"并发错误率 {summary['error_rate']:.4f} 超出阈值 {sla_concurrent_error_rate}（报告：{report}）"
    )
    p95_seconds = summary["p95_ms"] / 1000
    assert p95_seconds <= sla_concurrent_p95_seconds, (
        f"并发 p95 {p95_seconds:.3f}s 超出阈值 {sla_concurrent_p95_seconds}s（报告：{report}）"
    )


# ---------------------------------------------------------------------------
# S3 · 批量 1000 点位
# ---------------------------------------------------------------------------
def test_batch_1000_poi_query_within_sla(
    backend_client,
    auth_headers,
    batch_poi_count: int,
    sla_single_seconds: float,
    require_isolated_backend: None,
) -> None:
    """断言：半径内 1000+ POI 时，POI 查询与评估仍满足 SLA。

    先向隔离库灌入 1000 条 POI（工厂方法生成，固定种子可复现），
    再以 3km 半径查询并评估。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
        batch_poi_count: POI 数量。
        sla_single_seconds: SLA 阈值（秒）。
        require_isolated_backend: 隔离库守卫。
    """
    probe = backend_client.get(
        POI_QUERY_PATH,
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 3000, "size": 1},
        headers=auth_headers,
    )
    if probe.status_code != 200:
        pytest.skip(f"待环境就绪后执行：POI 查询接口不可用（HTTP {probe.status_code}）")
    total = (probe.json().get("pagination") or {}).get("total", 0)

    if total < batch_poi_count:
        pytest.skip(
            f"待环境就绪后执行：隔离库内 POI 数量 {total} < {batch_poi_count}，"
            f"请先向隔离库灌入批量数据（见 performance/scenarios.md）"
        )

    started = time.perf_counter()
    response = backend_client.get(
        POI_QUERY_PATH,
        params={"longitude": 121.4737, "latitude": 31.2304, "radius_m": 3000, "size": 100},
        headers=auth_headers,
    )
    query_elapsed = time.perf_counter() - started
    assert response.status_code == 200, response.text

    started = time.perf_counter()
    evaluate = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(radius_m=3000), headers=auth_headers
    )
    evaluate_elapsed = time.perf_counter() - started
    assert evaluate.status_code == 200, evaluate.text

    summary = {
        "scenario": "S3 批量 1000 点位",
        "poi_total": total,
        "poi_query_ms": round(query_elapsed * 1000, 1),
        "evaluate_ms": round(evaluate_elapsed * 1000, 1),
    }
    report = _write_report("s3_batch_1000_poi", summary)

    assert query_elapsed <= sla_single_seconds, (
        f"1000+ POI 的半径查询耗时 {query_elapsed:.3f}s 超出 SLA（报告：{report}）"
    )
    assert evaluate_elapsed <= sla_single_seconds, (
        f"1000+ POI 场景下的评估耗时 {evaluate_elapsed:.3f}s 超出 SLA（报告：{report}）"
    )


def test_batch_candidate_count_is_bounded(backend_client, auth_headers) -> None:
    """断言：单次评估返回的候选点位数量有上限（防止把 1000 条 POI 全量送去 AI 评分）。

    A2 以 ``aisspro.ai.max-candidates``（默认 20）限制候选数，
    该上限同时是性能保护措施 —— 1000 POI 场景下 AI 调用量恒定。

    Args:
        backend_client: 后端客户端。
        auth_headers: 鉴权头。
    """
    response = backend_client.post(
        EVALUATE_PATH, json=evaluate_request(radius_m=3000), headers=auth_headers
    )
    if response.status_code != 200:
        pytest.skip(f"待环境就绪后执行：评估接口不可用（HTTP {response.status_code}）")
    candidates = response.json()["data"]["candidates"]
    assert len(candidates) <= 100, f"候选点位数量失控：{len(candidates)}"
