# 性能实测摘要（A5 QA · 评审问题 11）

> **本地开发栈 · 非生产拓扑 · 仅作 Sprint 1 回归基线。**
> **合同性能验收（≤5s）必须在交付环境复跑；本地数字不作验收结论。**
> （Chief 2026-12-06 要求；该声明已由生成器 `performance/test_performance_sla.py` 写入**每一份** JSON 产物）

> 数据来源：**实测产物**（`reports/performance/*.json`）。
> 运行条件：QA 专用后端实例在线（连 QA 专用库 `aisspro_qa_api`，**非**开发库 `aisspro`）、
> AI 服务 8000 在线、测试账号已配置进后端 `AUTH_USERS`；
> S3 另需库内 POI 数 ≥ 1000（实测 1339）。
> **无估算值**；未执行场景一律标注「待环境就绪后执行」，不填占位数值。
> 本轮记录时间：**2026-12-13 21:55**（各 JSON 产物的 `measured_at` 字段为唯一时间来源）。
> **产物刷新机制提醒**：`performance/` 下的用例在**每次全量运行**（`pytest -q` / `tools/measure_coverage.py`）
> 都会重写同目录 JSON 产物。因此**摘要与 JSON 必须同轮同步** —— 本文件数值已对齐 21:55 产物；
> 若复核时 JSON 的 `measured_at` 与本表不一致，**以 JSON 为准**并请同步本表。
>
> **例外（前端渲染类产物）**：`s3_heatmap_render.json` 由 **Cypress 用例**
> `e2e/cypress/e2e/08-heatmap-render.cy.ts` 产出（前端 Vite dev server + 浏览器实测），
> **不由 `pytest -m perf` 重写**，故其 `measured_at` 与上面几份 pytest 产物**不同轮次**，
> 各自以其 `measured_at` 为准。该产物测的是 **NF-001 第二条验收「热力图渲染 < 3s」**，
> 口径与判定见 `reports/evidence/NF-001-响应时间验收-2026-12-21.md`。

> **本表数值取自同目录 JSON 产物**（产物为唯一事实来源）。不同轮次实测会有小幅波动，
> 复核时以 JSON 为准。

## 一、场景实测结果（本轮）

| 场景 | 断言 | 请求数 | 错误数 | 错误率 | p50 | p95 | p99 | max | 结论 |
|---|---|---|---|---|---|---|---|---|---|
| **S1 单次选址评估** | p95 ≤ **5 秒** | 15 | 0 | 0.0% | 28.9 ms | **34.2 ms** | 47.7 ms | 47.7 ms | ✅ **余量约 146 倍** |
| **S1 单次评估（最差）** | 最差耗时 ≤ **5 秒** | 10 | 0 | 0.0% | 32.3 ms | 35.2 ms | 35.2 ms | **35.2 ms** | ✅ |
| **S2 并发 100 用户** | 错误率 ≤ 1% 且 p95 ≤ 15 秒 | 500 | 0 | **0.0%** | 780.0 ms | **852.8 ms** | 875.9 ms | 1537.6 ms | ✅ 吞吐 **125.14 rps** |
| **S3 批量 1000 POI** | POI 查询与评估仍在 SLA 内 | — | 0 | 0.0% | POI 查询 **7.8 ms** | 评估 **34.7 ms** | — | — | ✅ 库内 **1339** 个 POI（≥1000），两项均远低于 5 秒 |
| **NF-001 ② 竞品热力图渲染**（前端 · Cypress 实测） | max ≤ **3 秒**（判据 A 首屏可见） | 5 | 0 | 0.0% | 326.7 ms | 432.7 ms | — | **432.7 ms** | ✅ **余量约 6.9 倍** |

## 二、关键结论

1. **看板硬指标达成（本地口径）**：单次选址评估 p95 = **34.2 ms**，远低于 5 秒门槛（余量约 146 倍）；
   最差单次 35.2 ms。切片链路的实时性在本地开发栈上不构成验收风险 ——
   但**这不构成交付环境的验收结论**，须在交付环境复跑。
2. **并发 100 用户**：500 次请求 **0 错误**（错误率 0% ≤ 1%），p95 852.8 ms ≤ 15 秒，
   吞吐 125.14 rps —— 后端在切片流量下表现稳定（同样为本地口径）。
   **注意**：S2 吞吐/p95 相对上一轮（865.9 ms / 122.88 rps）仅有小幅波动，
   原因是本机负载与并发环境差异，**不代表容量提升**，更不构成生产容量结论。
3. **S3 亦已达成**：库内已灌入 **1339** 条 POI（≥1000 门槛），3 km 半径 POI 查询 **7.8 ms**、
   随后的选址评估 **34.7 ms**，两项均远低于 5 秒 SLA。
4. **NF-001 ② 热力图渲染 < 3s（前端实测，2026-12-21 14:03）**：判据 A「端到端首屏可见」
   5 次采样 min **301.8 ms** / mean **356.1 ms** / p50 **326.7 ms** / p95 **432.7 ms** /
   max **432.7 ms**，错误 0 —— **max 远低于 3 秒门槛（余量约 6.9 倍）**；
   判据 B「组件内部渲染（CSV 加载完成 → 热力计算 → draw() 结束）」max **208.1 ms**。
   数据为**合成竞品**（SYNTHETIC DATA / data_source=FIXTURE），本地单机开发栈，
   **不构成合同性能验收结论**，须在交付环境复跑。
5. **口径提醒**：压测会写库 —— 压测期间后端必须以 **QA 专用库**启动，
   并按 `performance/scenarios.md` 调高限流阈值（默认 120 次/分钟/用户会误触 3003），
   避免污染开发库 `aisspro`。QA 侧用 `AISS_BACKEND_DB_NAME` 显式声明后端实际连的库。
5. **产物来源声明**：AI 评分服务取自 `aisspro/ai:0.1.0` **运行实例**（`http://localhost:8000`）——
   已独立复核：容器内 `reports/assets/confusion_matrix.png` 的 sha256 与仓库已提交的 Linux 基准图
   **完全一致**（`473b5986…57ef`），故与 `reports/evaluation.md` 口径同源。
   该产物**非** A/B 容器内重训产物（A/B 口径见 `docs/accuracy-ab-plan.md`）。

## 三、复现命令

```bash
cd 07_测试与质量
# 指向 QA 专用后端（连 QA 专用库，非开发库），测试账号须已在 AUTH_USERS 中配置
AISS_BASE_URL=http://127.0.0.1:18081 \
AISS_TEST_USER=viewer AISS_TEST_PASSWORD="$AISS_TEST_PASSWORD" \
AISS_BACKEND_DB_NAME=aisspro_qa_api \
AISS_RATE_LIMIT_MAX_REQUESTS=200 \
python3 -m pytest -m perf -q          # 产出 reports/performance/*.json

# NF-001 ② 热力图渲染（前端）—— 由 Cypress 用例产出，前端 dev server 须先起
cd 03_前端项目 && VITE_API_TARGET=http://127.0.0.1:18081 VITE_DEMO_AUTH=false \
  npx vite --host 127.0.0.1 --port 5174 --strictPort
cd ../07_测试与质量/e2e && set -a && . ../.qa-local-backend.env && set +a
CYPRESS_BASE_URL=http://127.0.0.1:5174 AISS_BASE_URL=http://127.0.0.1:18081 \
  npx cypress run --spec "cypress/e2e/08-heatmap-render.cy.ts"   # 产出 s3_heatmap_render.json
```

## 四、产物清单

| 文件 | 内容 |
|---|---|
| `reports/performance/s1_single_evaluation.json` | S1 单次评估 15 次采样分布 |
| `reports/performance/s1_single_evaluation_max.json` | S1 最差单次耗时分布 |
| `reports/performance/s2_concurrent_100_users.json` | S2 并发 100 用户吞吐与分位 |
| `reports/performance/s3_batch_1000_poi.json` | S3 批量 1000 POI（POI 总数 / 查询耗时 / 评估耗时） |
| `reports/performance/s1_evaluation_scoring.json` | S1 评分计算耗时（NF-001 第一条验收，35 次采样，含 `ai_degraded` 证据） |
| `reports/performance/s3_heatmap_render.json` | NF-001 ② 热力图渲染耗时（**前端 Cypress 实测**，判据 A/B 双指标） |

> 每份 JSON 均自带 `environment` / `topology_note` / `acceptance_note` / `backend_url` /
> `backend_db` / `ai_service_url` / `ai_artifact_source` / `measured_at` 字段 —— **环境口径由生成器强制写入**，
> 后续新增场景不会漏标。

> **无效运行不入库**：全部请求失败、无成功样本的运行会被标记 `status: invalid`，
> 失真的耗时/吞吐字段一律置 `null`，**不得**被引用为压测结果。

## 五、历史轮次留痕（数字漂移说明）

| 轮次 | S1 p95 | S2 p95 / 吞吐 | S3 POI 查询 / 评估 | 记录位置 |
|---|---|---|---|---|
| 第一轮（2026-12-05） | 90.8 ms | 1913.5 ms / 66.21 rps | 9.8 ms / 53.1 ms | README（二·一节曾引用） |
| 第二轮（2026-12-05 晚） | 76.2 ms | 1395.9 ms / 77.52 rps | 9.8 ms / 53.1 ms | 本文件旧版摘要 |
| 第三轮（2026-12-06 17:56） | 52.5 ms | 1829.7 ms / 62.30 rps | 9.2 ms / 49.8 ms | 本文件旧版 + README |
| 第四轮（2026-12-06 19:42） | 32.6 ms | 1507.4 ms / 91.66 rps | 8.3 ms / 36.2 ms | 本文件上一版 + 同目录 JSON |
| 第五轮（2026-12-06 20:12） | 31.1 ms | 865.9 ms / 122.88 rps | 8.1 ms / 33.1 ms | 本文件上一版 + 同目录 JSON |
| **本轮（2026-12-13 21:55）** | **34.2 ms** | **852.8 ms / 125.14 rps** | **7.8 ms / 34.7 ms** | **本文件 + 同目录 JSON（已同步）** |

> **数字漂移口径**：各轮差异主要来自**本机负载与并发环境**（同一镜像、同一 QA 专用库），
> **不是**版本性能变化，也**不能**据此推断生产容量。复核一律以同目录 JSON 的 `measured_at` 为准。

> **本轮同时修正了一处留痕不一致**：此前 README、性能摘要、入库 JSON 三处的数字分属不同轮次，
> 而本文件曾声明「JSON 产物为唯一事实来源」—— 现已统一到**同一轮实测**，
> 三处数字一致；历史轮次仅在本表并列留痕。
