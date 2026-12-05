# AI 评分服务契约（Backend ↔ AIEngineer）

> **文档编号**：AIC-202612-001
> **版本**：v1.0（Sprint 1 · 垂直切片 MVP）
> **维护人**：A2 Backend（消费方）· 对接方：A3 AIEngineer（提供方）
> **契约来源**：`00_项目管理/03_协同看板.md`「契约冻结」→ 接口 2｜AI 评分服务
> **状态**：**已冻结**（随接口 1 冻结生效，三方逐字段对齐，不得单方面变更）

---

## 〇、一句话说明

Backend 在选址评估流程中，把半径内候选点位的三项特征（POI 数量、租金单价、人口密度）
批量提交给 AI 评分服务，AI 返回 **0–100 综合分 + 五维分解 + 风险等级**，
Backend 合并权重后落库 `location_scores` 并返回给前端。

---

## 一、接口

```http
POST {AI_SERVICE_URL}/api/v1/ai/score
Content-Type: application/json
```

| 项 | 值 |
|---|---|
| 基址 | `AI_SERVICE_URL`（默认 `http://localhost:8000`） |
| 路径 | `/api/v1/ai/score` |
| 方法 | POST |
| 编码 | UTF-8 / JSON |
| 超时 | `AI_SERVICE_TIMEOUT_SECONDS`（默认 30 秒），连接超时与读取超时同值 |
| 实现方 | @AIEngineer（`05_AI模型项目/src/aisspro_ai/app.py`） |
| 契约来源 | `05_AI模型项目/src/aisspro_ai/schemas.py`（`ScoreRequest` / `ScoreResponse`） |

### 辅助接口（@AIEngineer 提供，Backend 未调用）

| 路径 | 说明 |
|---|---|
| `GET /health` | 健康检查（`status=healthy/degraded`、`model_loaded`、`model_version`），供 @DevOps 探活 |
| `GET /api/v1/ai/dimensions` | 维度注册表与默认权重，供前端渲染维度图，避免硬编码维度编码 |

> Backend 的维度编码、中文标签与默认权重与 `/api/v1/ai/dimensions` 保持一致
> （见 `common/util/WeightNormalizer.java`），**前端也应以此接口为准**。

---

## 二、请求

```json
{
  "candidates": [
    {
      "location_id": 11,
      "longitude": 121.4737,
      "latitude": 31.2304,
      "poi_count": 42,
      "rent_per_sqm": 760,
      "population_density": 18300
    }
  ],
  "weights": {
    "traffic": 0.3,
    "population": 0.2,
    "rent": 0.2,
    "competition": 0.2,
    "visibility": 0.1
  },
  "brand_type": "餐饮"
}
```

### 2.1 字段说明

| 字段 | 类型 | 必填 | 约束 | 来源 |
|---|---|---|---|---|
| `candidates` | array | 是 | 至少 1 条；条数 ≤ `AI_MAX_CANDIDATES`（默认 500），后端另按 `AI_CANDIDATE_LIMIT`（默认 20）收敛 | 后端组装 |
| `candidates[].location_id` | int | 是 | ≥ 1；后端给定的 `locations.id` | 后端 |
| `candidates[].longitude` | float | 是 | −180 ~ 180 | POI 坐标（WGS84） |
| `candidates[].latitude` | float | 是 | −90 ~ 90 | POI 坐标（WGS84） |
| `candidates[].poi_count` | int | 是 | ≥ 0；候选点位周边 300 米内 POI 数量 | A4 `poi_category_stats_within_radius` |
| `candidates[].rent_per_sqm` | float | 是 | **> 0**；最近租金样本单价（元/㎡/月） | A4 `rent_samples` 最近点 |
| `candidates[].population_density` | float | 是 | ≥ 0；最近行政区人口密度（人/km²） | A4 `population_density` 最近点 |
| `weights` | object | 否 | 键必须是 5 个维度编码之一；值有限且非负；空字典非法 | 用户请求归一化后 |
| `brand_type` | string | 否 | ≤ 32 字符；6 值枚举 | 用户请求 |

> **注意**：AI 侧的 `Candidate` 模型为 `extra="forbid"`，**多传字段会被直接拒绝**。
> Backend 因此严格只发送上表 6 个候选字段。

### 2.2 权重归一化算法（两侧必须一致）

Backend 的 `WeightNormalizer.normalize()` 与 AI 侧的 `aisspro_ai.scoring.normalize_weights()`
**逐行对齐**，保证后端返回的 `weight` / `contribution` 与 AI 侧完全相同：

1. 用户权重**合并到默认权重**（未指定的维度保留默认值）：

   ```
   traffic 0.30 / population 0.20 / rent 0.20 / competition 0.20 / visibility 0.10
   ```

2. 总和归一化到 1.0；
3. 各维度权重四舍五入到 **4 位小数**；
4. 用**最大余数法**把舍入误差补到权重最大的维度上，保证权重之和**严格等于 1.0**；
5. 全部权重为 0 → 双方都拒绝（AI 侧 4001，Backend 侧 4001）。

> 该算法一旦变更必须同步改动双方并记录在看板决策日志中。

---

## 三、响应

```json
{
  "model_version": "xgb-loc-v1",
  "scored_at": "2026-12-05T10:00:00Z",
  "results": [
    {
      "location_id": 11,
      "total_score": 82.5,
      "risk_level": "LOW",
      "dimensions": [
        { "code": "traffic", "label": "人流量", "score": 88.0, "weight": 0.3, "contribution": 26.4 }
      ]
    }
  ]
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `model_version` | string | 模型版本号；与 `MODEL_VERSION` 期望值不一致时 Backend 记录告警但不阻断 |
| `scored_at` | string | ISO8601（UTC）；无法解析时 Backend 回退为当前时间 |
| `results` | array | 各候选点位的评分结果，顺序与请求一致 |
| `results[].location_id` | int | 与请求一致 |
| `results[].total_score` | float | 综合得分（0–100），等于各维度 `contribution` 之和 |
| `results[].risk_level` | string | `LOW` / `MEDIUM` / `HIGH` |
| `results[].dimensions` | array | 5 个维度的分解明细 |

### 3.1 维度编码

| code | label | 含义 |
|---|---|---|
| `traffic` | 人流量 | 交通站点与客流特征 |
| `population` | 客群匹配度 | 周边人口与消费力特征 |
| `rent` | 租金性价比 | 周边租金与预算匹配 |
| `competition` | 竞争环境 | 同业态竞品密度与强度 |
| `visibility` | 可视性与可达性 | 临街可视性与交通可达性 |

---

## 四、错误语义与降级约定

AI 服务的异常会被 Backend 映射为统一响应体中的错误码（分段：1xxx 系统 / 2xxx 业务 /
3xxx 权限 / 4xxx 参数 / 5xxx API）：

| AI 侧情况 | Backend 错误码 | HTTP | 提示 |
|---|---|---|---|
| 连接失败 / 读取超时 | `5002` | 503 | AI 评分服务暂不可用，请稍后重试 |
| AI 返回 5xx（含模型未就绪 503） | `5002` | 503 | AI 评分服务暂不可用，请稍后重试 |
| AI 返回 4xx（请求被拒绝） | `5001` | 502 | AI 评分服务拒绝了本次请求 |
| 响应体无法解析 | `5001` | 502 | AI 评分服务调用异常 |
| `results` 为空 | `5001` | 502 | AI 评分服务返回结果为空 |
| 缺少某个维度的分解 | `5001` | 502 | AI 评分结果缺少维度: {code} |
| 缺少某个候选点位的结果 | `5001` | 502 | AI 评分结果不完整，缺少候选点位 {id} |

### 4.1 降级原则（硬性）

> **AI 服务不可用时，Backend 必须返回明确错误码与提示（`5002` / HTTP 503），
> 绝不静默返回假数据。**

具体表现为：

- 评估流程**整体中断**，不返回任何 `candidates`；
- **不落库** `location_scores`（事务回滚，不产生无评分的脏评分记录）；
- **不返回**未经 AI 评分的候选点位，也不使用本地规则伪造分数；
- AI 服务恢复后重新调用即可，前端可据此提示用户重试。

### 4.2 特征兜底（数据层缺失时）

AI 接口要求 `rent_per_sqm > 0`、`population_density ≥ 0`，当数据层确实没有样本时，
Backend 按以下顺序兜底（**兜底是数据补全，不是伪造评分**，且会在日志中告警）：

| 特征 | 兜底顺序 |
|---|---|
| `rent_per_sqm` | 3000 米内最近租金样本 → 配置项 `aisspro.evaluation.default-rent-per-sqm`（默认 800） |
| `population_density` | 3000 米内最近行政区人口密度 → `0`（AI 侧允许） |
| `poi_count` | 300 米内 POI 计数 → `0` |

---

## 五、调用时序（接口 1 内部）

```
前端 POST /api/v1/locations/evaluate
  │
  ├─ 1. 入参校验（Bean Validation + 权重归一化）
  ├─ 2. A4 pois_within_radius(lon, lat, radius)  → 候选 POI
  ├─ 3. 逐候选： upsert locations（自然键：名称+坐标+业态） → location_id
  ├─ 4. 逐候选： 组装 AiCandidate（poi_count / rent_per_sqm / population_density）
  ├─ 5. POST {AI_SERVICE_URL}/api/v1/ai/score   ← 本契约
  ├─ 6. 合并维度与权重（weight 以后端归一化结果为准，contribution = score × weight）
  ├─ 7. 落库 location_scores（dimensions 以 JSONB 存储）
  └─ 8. 返回 {evaluation_id, candidates[], model_version, data_freshness}
```

---

## 六、联调检查清单（@AIEngineer 侧）

- [ ] `POST /api/v1/ai/score` 返回的 `results` 条数与请求 `candidates` 条数一致、顺序一致；
- [ ] 每个 `results[i].dimensions` 含**全部 5 个**维度（`traffic` / `population` / `rent` / `competition` / `visibility`）；
- [ ] 各维度 `weight` 之和严格等于 1.0（4 位小数，最大余数法）；
- [ ] `contribution = round(score × weight, 2)`，`total_score = Σ contribution`；
- [ ] `risk_level` 取值为 `LOW` / `MEDIUM` / `HIGH`；
- [ ] 模型产物未就绪时返回 **503**（而非 500），便于 Backend 区分「未就绪」与「服务异常」；
- [ ] `POST /api/v1/ai/score` 的 `weights` 仍使用**未归一化**的部分权重即可，AI 侧会自行归一化（Backend 已归一化后传入，两侧结果一致）。

---

## 七、配置项（Backend 侧）

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `AI_SERVICE_URL` | `http://localhost:8000` | AI 评分服务基址 |
| `AI_SERVICE_TIMEOUT_SECONDS` | `30` | 连接与读取超时（秒） |
| `AI_CANDIDATE_LIMIT` | `20` | 单次评估提交给 AI 的候选点位上限 |
| `MODEL_VERSION` | `xgb-loc-v1` | 期望的模型版本；与实际不一致时记录告警 |

---

## 八、变更约束

1. 请求 / 响应**字段名与字段层级不得单方面变更**；
2. 权重归一化算法变更必须**同步双方**并记录在 `00_项目管理/03_协同看板.md` 决策日志；
3. 新增维度编码属于契约变更，须走看板「契约先冻结再实现」流程；
4. AI 侧新增可选字段时，Backend 侧使用 `extra="forbid"` 反序列化会失败 —— 需双方同步放宽后再发布。

---

## 九、数据真实性声明

- 当前模型使用 **SYNTHETIC DATA** 训练，评估指标仅用于验证方法学，**不可对标真实业务准确率**；
- Backend 响应中的 `data_source` 来自 A4 的 `aisspro_data_source(source)` 映射
  （`FIXTURE` → `FIXTURE`，其余来源系统 → `LIVE`），二者不可混淆；
- 甲方真实业务数据（品牌历史门店 / 成交 / 租金）尚未提供（看板 D4）。
