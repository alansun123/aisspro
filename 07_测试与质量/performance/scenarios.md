# 性能测试场景定义（评审问题 11）

> 责任人：**A5 QA** ｜ 关联看板：评审问题 11「性能测试场景定义」｜ 切片 V5
> 实现：[`test_performance_sla.py`](test_performance_sla.py)（pytest，可直接执行）
> 　　　[`locustfile.py`](locustfile.py)（Locust，供 CI 做持续压测）

---

## 一、指标来源与效力

| 阈值 | 来源 | 效力 |
|---|---|---|
| 单次选址评估 **≤ 5 秒** | 看板「契约冻结」与本迭代交付要求 | **合同硬指标**，不可协商 |
| 并发 100 用户错误率 ≤ 1% | QA 提案 | **待 Chief 批准**后固化到 `performance/conftest.py` |
| 并发 100 用户 p95 ≤ 15 秒 | QA 提案（单次预算的 3 倍） | **待 Chief 批准** |
| 批量 1000 点位：POI 查询与评估均 ≤ 5 秒 | QA 提案（沿用单次预算） | **待 Chief 批准** |

> 所有阈值均可用环境变量覆盖（`AISS_SLA_SINGLE_SECONDS` 等），便于后续校准而不改代码。

---

## 二、场景定义

### S1 · 单次选址评估（≤ 5 秒）

**目的**：验证单用户在正常负载下的端到端响应时间。

| 项 | 值 |
|---|---|
| 接口 | `POST /api/v1/locations/evaluate` |
| 样本量 | 15 次（覆盖 500m / 1km / 3km 三种半径轮转） |
| 断言 | `p95 ≤ 5s` 且 `max ≤ 5s`；错误数为 0 |
| 数据 | 固定种子生成的 fixture 点位（`SYNTHETIC DATA`） |
| 统计 | 记录 min / mean / p50 / p95 / p99 / max，落盘 `reports/performance/s1_*.json` |

**端到端链路**（耗时构成，用于定位瓶颈）：

```
HTTP → 参数校验 → PostGIS 半径查询(GiST) → 特征聚合(人口/租金/交通/竞品)
      → AI 评分服务 HTTP 调用 → 五维合并 → 落库(location_scores) → 响应
```

> 注：A2 以 `aisspro.ai.max-candidates`（默认 20）限制候选数量，
> 因此**候选数量不影响耗时**，S1 的耗时主要由「半径查询 + AI 调用 + 落库」决定。

### S2 · 并发 100 用户

**目的**：验证 100 并发下的稳定性与尾延迟。

| 项 | 值 |
|---|---|
| 并发用户数 | 100（`AISS_PERF_CONCURRENT_USERS`） |
| 每用户请求数 | 5（`AISS_PERF_ITERATIONS_PER_USER`） |
| 总请求量 | 500 |
| 断言 | 错误率 ≤ 1%；p95 ≤ 15s；**无 5xx** |
| 附加 | 记录吞吐量（req/s）与墙钟时间 |

**限流交互说明**：后端默认限流 120 次/分钟/用户（`aisspro.rate-limit.requests-per-minute`）。
100 并发 × 5 次 = 500 次请求**会触发限流**（3003）。压测时须二选一：

1. 把限流阈值调高（`RATE_LIMIT_REQUESTS_PER_MINUTE=10000`）—— 压测接口真实吞吐；
2. 或保持默认阈值 —— 此时测的是「限流生效后的降级行为」，断言改为「错误率与 3003 占比」。

> **默认按方案 1 执行**，并在报告中显式记录所用阈值，避免把限流响应混进耗时统计。

### S3 · 批量 1000 点位

**目的**：验证大范围批量场景下的稳定性（评审问题 11 明确要求）。

| 项 | 值 |
|---|---|
| 半径 | 3000m |
| POI 总量 | ≥ 1000（向**隔离库** `aisspro_qa_test` 灌入） |
| 断言 | POI 分页查询 ≤ 5s；评估接口 ≤ 5s；候选数量有上限 |

**灌数方式**（可复现，不触碰开发库）：

```bash
# 在隔离库中灌入 1000 条 POI（固定种子 20261205）
# 连接参数统一取自 qa_env.py（PostGIS 端口自动发现 + 口令从 .env 读取，不硬编码）
python3 - <<'PY'
import psycopg2
from factories.db_factory import seed_pois_around
from qa_env import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                        password=DB_PASSWORD, dbname=DB_NAME)
seed_pois_around(conn, count=1000, radius_m=2900)
conn.close()
PY
```

> **批量场景的关键约束**：A2 把候选点位上限设为 `ai.max-candidates`（默认 20），
> 因此 1000 条 POI **不会**全部送去 AI 评分 —— 批量压力落在「半径查询 + 特征聚合 + 落库」上。
> `test_batch_candidate_count_is_bounded` 固化了这一保护。

---

## 三、执行前置条件

1. 后端以**隔离库**启动：`POSTGRES_DB=aisspro_qa_test POSTGRES_PORT=55432`
2. AI 评分服务在线（`http://localhost:8000`）
3. 后端限流阈值调高（见 S2 说明）
4. `AISS_RATE_LIMIT_REQUESTS_PER_MINUTE` 与后端实际配置一致

```bash
cd 07_测试与质量
python3 -m pytest performance/ -m perf -v
```

---

## 四、Locust 持续压测（可选）

```bash
pip install locust
locust -f performance/locustfile.py --host http://localhost:8080 \
      -u 100 -r 20 -T 5m --headless -o reports/performance/locust_report.html
```

---

## 五、结果记录

| 文件 | 内容 |
|---|---|
| `reports/performance/s1_single_evaluation.json` | S1 耗时分布 |
| `reports/performance/s2_concurrent_100_users.json` | S2 并发统计 + 吞吐量 |
| `reports/performance/s3_batch_1000_poi.json` | S3 批量场景耗时 |
| `reports/performance/locust_report.html` | Locust 报告（可选） |

> **所有数字必须来自实际执行输出**。后端未就绪时用例跳过并在报告中标注
> 「待环境就绪后执行」，**不得填入估算值**。
