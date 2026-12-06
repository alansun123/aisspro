# 05_AI模型项目 — AISSPRO AI 评分服务

> **A3 AIEngineer 工作区** | Sprint 1 垂直切片 MVP · 切片 V2
> 契约来源：`00_项目管理/03_协同看板.md` →「接口 2｜AI 评分服务」（已冻结）

---

## 一、我的职责与交付范围

**职责**：作为 AISSPRO「AI智能选址系统」的 A3 AI 算法工程师，负责**选址评分与推荐模型**，
为切片链路提供可被 `@Backend` 直接调用的 AI 评分能力：

```
选址评估表单 → POST /api/v1/locations/evaluate（@Backend）
            → POST /api/v1/ai/score（@AIEngineer，本目录）
            → 地图标注 + 维度图（@Frontend）
```

**本切片（V2）交付范围**：

| # | 交付物 | 状态 |
|---|---|---|
| 1 | 特征工程：原始点位属性 → 12 项工程化特征 → 5 维评分 | ✅ 已完成 |
| 2 | 训练：按冻结版本号钉死生产算法 + XGBoost/LightGBM 信息性对比（固定随机种子） | ✅ 已完成 |
| 3 | 权重机制：请求权重参与综合分，总和归一化到 1.0 | ✅ 已完成 |
| 4 | 服务化：FastAPI `POST /api/v1/ai/score` + `GET /health` | ✅ 已完成 |
| 5 | OpenAPI 规范 `docs/openapi.yaml` | ✅ 已完成 |
| 6 | 评估报告 `reports/evaluation.md`（实测指标） | ✅ 已完成 |

**不在我的范围**：业务 API 与数据库（`04_后端项目/`）、前端页面（`03_前端项目/`）、
数据采集与 ETL（`06_数据工程/`）、CI/CD 与容器化（`08_基础设施/`）。

> **⚠️ 数据真实性声明（最重要）**
> 甲方真实业务数据（品牌历史门店 / 成交 / 租金）**截至 Sprint 1 尚未提供**。
> 本目录全部训练与评估数据均为程序生成的 **SYNTHETIC DATA（合成数据）**，
> 模型指标仅用于验证方法学与工程链路可用性，**不可直接对标真实业务准确率**。
> 代码、模型元信息、评估报告与接口文档中均已显式标注 `SYNTHETIC DATA`。
> 甲方数据到位后的切换步骤见 [`models/README.md` 第四节](models/README.md#四换用真实数据时怎么做)。

---

## 二、产出索引

| 路径 | 说明 | 入库 |
|---|---|---|
| `src/aisspro_ai/features.py` | 特征工程 + 12 项特征规格 + 5 维评分注册表 | ✅ |
| `src/aisspro_ai/synthetic_data.py` | 合成数据生成（**SYNTHETIC DATA**，固定 seed） | ✅ |
| `src/aisspro_ai/artifacts.py` | 模型包持久化（joblib + metadata.json） | ✅ |
| `src/aisspro_ai/scoring.py` | 权重归一化 / 维度分解 / 风险等级 | ✅ |
| `src/aisspro_ai/schemas.py` | 请求响应模型（逐字段对齐冻结契约） | ✅ |
| `src/aisspro_ai/app.py` | FastAPI 应用 | ✅ |
| `src/aisspro_ai/config.py` | 环境变量配置（路径 / 端口 / 种子 / 产物目录） | ✅ |
| `models/train.py` | 训练 + XGBoost/LightGBM 信息性对比 + 产出产物（生产算法由版本号钉死） | ✅ |
| `models/README.md` | **模型再生成说明**与常见问题 | ✅ |
| `models/artifacts/` | 模型二进制 + 元信息 + 合成数据集 | ❌ 已 gitignore |
| `tests/test_scoring.py` | 权重归一化 / 特征工程 / 风险等级单测（15 项） | ✅ |
| `tests/test_api.py` | 接口契约 / 权重生效 / contribution 自洽（12 项） | ✅ |
| `scripts/run_service.sh` | 启动服务（**不依赖 pip install**） | ✅ |
| `scripts/smoke_test.sh` | curl 冒烟测试（含断言） | ✅ |
| `scripts/export_openapi.py` | 生成 `docs/openapi.yaml` | ✅ |
| `docs/openapi.yaml` | **API 契约位置**（OpenAPI 3.1） | ✅ |
| `reports/evaluation.md` | **评估报告**：实测指标 / 特征重要性 / 混淆矩阵 | ✅ |
| `reports/assets/confusion_matrix.png` | 混淆矩阵图 | ✅ |

---

## 三、训练与评估命令

```bash
cd 05_AI模型项目

# 0) 准备环境（解释器必须为 Python 3.12；macOS 需先 brew install libomp，详见 models/README.md）
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 1) 训练 + 算法对比（信息性）+ 产出模型与指标（一条命令，可复现）
.venv/bin/python models/train.py

# 2) 运行测试（单元 + 接口，共 27 项）
.venv/bin/python -m pytest tests/ -v

# 3) 启动服务（默认端口 8000）
bash scripts/run_service.sh

# 4) 冒烟验证（curl + 断言）
bash scripts/smoke_test.sh

# 5) 重新导出 OpenAPI 契约
.venv/bin/python scripts/export_openapi.py
```

常用训练参数：

```bash
.venv/bin/python models/train.py --n-samples 5000 --seed 42
.venv/bin/python models/train.py --output-dir models/artifacts
```

---

## 四、模型再生成方式

模型二进制（`*.joblib` / `*.pkl` / `*.onnx`）**已由 `.gitignore` 排除**，
仓库只保存**可复现的生成过程**而非生成结果。**一条命令**即可完整再生：

```bash
cd 05_AI模型项目
.venv/bin/python models/train.py
```

该命令会端到端完成：生成合成数据 → 划分 train/valid/test → 训练 XGBoost 与 LightGBM
→ 验证集对比（**信息性记录**）→ 按冻结版本号钉死的生产算法（`xgb-loc-v1` → `xgboost`）
在 train+valid 重训 → 在独立 test 集上报最终指标 →
产出模型包 / 元信息 / 指标 JSON / 混淆矩阵图。

固定随机种子（默认 `42`）+ `requirements.txt` 全部依赖钉到精确版本（`==`）
+ **解释器钉 Python 3.12**，保证**同一环境下两次运行指标逐位一致**（已实测验证）。
可复现口径为「同一操作系统 + 同一解释器 + 同一钉版」；
**macOS 本地与 Linux（镜像 / CI）的 XGBoost 指标有小幅差异**，
报告与验收一律以 **Linux 容器 / CI** 的数值为准（详见 `reports/evaluation.md` §8.6 / §8.7）。
详细说明见 [`models/README.md`](models/README.md)。

---

## 五、API 契约位置

**冻结契约原文**：`00_项目管理/03_协同看板.md` →「接口 2｜AI 评分服务」

**本服务的 OpenAPI 规范**：[`docs/openapi.yaml`](docs/openapi.yaml)

| 方法 | 路径 | 用途 | 消费方 |
|---|---|---|---|
| POST | `/api/v1/ai/score` | 候选点位批量评分（0–100 综合分 + 5 维分解） | @Backend |
| GET | `/health` | 健康检查（探活 / 就绪） | @DevOps |
| GET | `/api/v1/ai/dimensions` | 评分维度注册表与默认权重 | @Frontend / @Backend |

### 请求 / 响应示例

```jsonc
// POST /api/v1/ai/score
{
  "candidates": [
    { "location_id": 1, "longitude": 121.4737, "latitude": 31.2304,
      "poi_count": 42, "rent_per_sqm": 760, "population_density": 18300 }
  ],
  "weights": { "traffic": 0.3 },   // 可只传部分维度，未传的取默认权重
  "brand_type": "餐饮"
}
```

```jsonc
// 响应
{
  "model_version": "xgb-loc-v1",
  "scored_at": "2026-12-05T04:01:49Z",
  "results": [
    {
      "location_id": 1,
      "total_score": 50.51,
      "dimensions": [
        { "code": "traffic", "label": "人流量", "score": 41.75,
          "weight": 0.3, "contribution": 12.53 }
      ],
      "risk_level": "MEDIUM"
    }
  ]
}
```

### 评分维度（5 项，权重可自定义，总和归一化到 1.0）

| code | label | 说明 |
|---|---|---|
| `traffic` | 人流量 | 周边人流与到访转化潜力 |
| `population` | 客群匹配度 | 目标客群规模与业态匹配度 |
| `rent` | 租金性价比 | 租金水平相对客群与预算的性价比 |
| `competition` | 竞争环境 | 周边同业态竞争激烈程度（越宽松分越高） |
| `visibility` | 可视性与可达性 | 曝光度与到达便利度 |

**权重语义**：
* 未传 `weights` → 默认权重（traffic 0.30 / population 0.20 / rent 0.20 / competition 0.20 / visibility 0.10）；
* 只传部分维度 → 与默认权重合并后整体归一化到 1.0；
* 响应中 `weight` 之和**严格等于 1.0**（最大余数法修正）；
* `contribution = score × weight`，`total_score = Σ contribution`，数值自洽。

### 枚举取值域对齐（看板 2026-12-05 冻结）

| 字段 | 取值域 | 本服务实现 |
|---|---|---|
| `locations.brand_type` | `餐饮` `零售` `咖啡` `便利店` `服饰` `健身`（6 值） | ✅ `features.py::BRAND_CATEGORIES` 完全一致 |
| `location_scores.risk_level` | `LOW` `MEDIUM` `HIGH`（3 值） | ✅ `scoring.py::compute_risk_level` 完全一致 |
| `pois.category` | 8 值 | 不涉及（由 @DataEngineer 的 `GET /api/v1/data/poi` 承载） |

> 看板已明确「变更原因：A3 逐业态特征系数需要真实业态分类；影响面 A4/A2/A5 三方，**A3 不改**」。
> 本目录据此**无需改动**，枚举与冻结域逐值一致。

---

## 六、可扩展性

| 扩展方向 | 改动点 | 备注 |
|---|---|---|
| 新增评分维度（8–12 项） | `features.py` 的 `DIMENSIONS` + 合成数据补对应 `y_*` 列 | 训练 / 评估 / 服务三层共用注册表，代码零改动 |
| 新增工程化特征 | `features.py` 的 `ENGINEERED_FEATURES` | 当前已用满 12 项；新增后需重新训练 |
| 新增业态 | `features.py` 的 `BRAND_PROFILES` + `BRAND_CATEGORIES` | one-hot 列数变化，需重新训练 |
| 空间分析（POI 半径聚合） | 由 @DataEngineer 的 `GET /api/v1/data/poi` 提供 | AI 侧只做轻量 haversine，刻意不引入 GeoPandas/GDAL |

---

## 七、质量门禁

```bash
# 单元测试 + 接口测试
.venv/bin/python -m pytest tests/ -v

# 代码风格（PEP 8 / 行宽 100）
.venv/bin/pip install black isort flake8
.venv/bin/black --check --line-length 100 src models tests scripts
.venv/bin/isort --check-only --profile black --line-length 100 src models tests scripts
.venv/bin/flake8 --max-line-length 100 src models tests scripts
```

---

## 八、已知限制与风险

1. **指标不可对标真实业务** —— 合成数据与真实业务分布存在差异，甲方数据到位后需重新训练并重新评估（看板 D4）。
2. **合成数据无真实时间序列** —— 未建模节假日、季节性、竞品开闭店时序，对短期波动的解释力有限。
3. **risk_level 阈值为经验值** —— 当前阈值基于默认权重的得分分布，权重被大幅改动时风险分级的业务含义需重新确认。
4. **无鉴权** —— 当前服务未接入 JWT，由 @DevOps 在网关层统一处理（对齐开发规范 7.2）。
5. **未做模型漂移监控** —— 需在 V6 切片与 @DevOps 一起补上模型版本与数据分布监控。
6. **macOS + Python 3.13 环境坑** —— `pip install -e .` 生成的 `.pth` 会因 hidden 标志位被 `site.py` 静默跳过，故本项目统一用 `scripts/run_service.sh`（`PYTHONPATH=src`）启动，详见 `models/README.md`。
