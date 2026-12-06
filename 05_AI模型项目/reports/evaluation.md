# AISSPRO AI 评分模型 · 评估报告

> **切片**：Sprint 1 垂直切片 MVP · V2（AI 算法）
> **模型版本**：`xgb-loc-v1`（单一来源 `config.MODEL_VERSION`，见 §8.4 缺陷 D-001）
> **生成时间**：2026-12-06（解释器统一钉 3.12 后在权威环境重训；训练产物 `trained_at=2026-12-06T04:10:16Z`）
> **运行环境**：Python 3.12.16 / Linux（arm64 与 amd64 实测逐位一致；与 `ai.Dockerfile` 的 `python:3.12-slim` 及 CI 同为 Linux，见 §8.6 / §8.7）
> **报告人**：A3 AIEngineer
> **数据来源**：**SYNTHETIC DATA（合成数据）**

---

## 〇、数据真实性声明（先读这一节）

> ⚠️ **本报告的全部指标均来自合成数据，不是甲方真实业务数据上的表现。**
>
> 甲方真实业务数据（品牌历史门店 / 成交 / 租金）截至 Sprint 1 尚未提供
> （协同看板阻塞项 **D4**）。本迭代使用**可复现合成数据**（固定随机种子 `42`，
> 生成脚本入库于 `src/aisspro_ai/synthetic_data.py`）训练与评估。
>
> 本报告中的 R² / AUC / Accuracy 等数字**仅用于证明方法学与工程链路可用**，
> **不可直接对标真实业务准确率**，也**不可作为甲方验收的性能承诺**。
> 甲方数据到位后必须重新训练、重新评估并更新本报告（步骤见 `models/README.md` 第四节）。
>
> 报告中不存在任何未经实际运行得到的数字。所有指标均贴出运行命令与真实输出。

---

## 一、数据说明

### 1.1 合成数据生成机制

| 项 | 值 |
|---|---|
| 样本量 | 3000 条候选点位 |
| 随机种子 | `42`（`numpy.random.default_rng`，全链路固定） |
| 正样本比例 | 51.80%（`y_suitable=1` 表示建议进入该点位） |
| 空间结构 | 5 个商业子中心 + 4 个住宅次中心 + 20% 零散点位，混入高斯抖动 |
| 业态 | 餐饮 / 零售 / 咖啡 / 便利店 / 服饰 / 健身（各带经营系数） |

真实属性按如下机制生成（`synthetic_data.py`）：

| 属性 | 生成机制 |
|---|---|
| `population_density` | 对数正态，均值由地段中心度 `centrality = exp(-到市中心距离/6km)` 与子中心加成驱动（σ=0.48） |
| `poi_count` | 泊松分布，强度 `6 + 330·centrality + 0.55·(人口密度/万)` |
| `rent_per_sqm` | `240 + 1450·centrality + 0.016·人口密度 + N(0,190)`，裁剪至 [140, 4500] |
| `y_*` 各维度标签 | 隐含真值 + 高斯观测噪声（σ 见下表） |

### 1.2 各维度的「真值」构成与信号强度

这是理解本报告指标的关键：**每个维度的得分本质上是我定义的、输入属性的可学习函数**，
因此 R² 反映的是「该函数的可学习程度」，而非真实业务精度。

| 维度 | 真值构成 | 观测噪声 σ | 实测 R²（test） |
|---|---|---|---|
| `traffic` 人流量 | 0.50·POI饱和 + 0.30·中心度 + 0.20·人口密度 | 5.0 + 3.2 | **0.9162** |
| `population` 客群匹配度 | 0.58·人口密度 + 0.22·业态客群系数 + 0.12·中心度 + 0.08·POI | 6.0 + 5.0 | **0.8373** |
| `rent` 租金性价比 | 0.66·(1 − 租金负载) + 0.18·人口密度 + 0.10·中心度 | 5.0 + 6.0 | **0.6516** |
| `competition` 竞争环境 | 0.70·(1 − 竞争强度) + 0.18·(1 − 中心度) + 0.12·(1 − 人口密度) | 6.5 + 3.9 | **0.8890** |
| `visibility` 可视性与可达性 | 0.45·POI饱和 + 0.32·中心度 + 0.15·人口密度 | 6.0 + 4.8 | **0.7918** |

> **信号强度的设计意图**：让每个维度都存在**可学习但非平凡**的信号
> （即 R² 落在 0.65–0.92 区间）。若某个维度的真值与输入属性无关，
> 该维度的分数就退化为噪声，整个综合分失去业务意义。
> §8 记录了首版 `rent` 维度因参考常数设置不当导致 R²=0.17 的缺陷及修正过程。

`rent` 维度的 R² 明显低于其他维度，原因是它的主信号 `(1 − 租金负载)` 与
`rent_per_sqm` 之间呈强非线性，且该维度叠加了相对更高的噪声 —— 这是设计使然，
不是缺陷。

---

## 二、特征工程

### 2.1 输入 → 特征矩阵

输入（契约字段）：`location_id / longitude / latitude / poi_count / rent_per_sqm / population_density`

**12 项工程化特征**（`features.py::ENGINEERED_FEATURES`）：

| # | 特征 | 来源 | 说明 |
|---|---|---|---|
| 1 | `poi_count` | raw | 半径内 POI 原始计数 |
| 2 | `rent_per_sqm` | raw | 候选点租金（元/㎡/月） |
| 3 | `population_density` | raw | 周边人口密度（人/km²） |
| 4 | `longitude` | raw | 候选点经度 |
| 5 | `latitude` | raw | 候选点纬度 |
| 6 | `dist_center_km` | engineered | 到人民广场的 haversine 球面距离（km） |
| 7 | `centrality_index` | engineered | `exp(-距离/6km)`，归一化到 [0,1] |
| 8 | `log_poi_count` | engineered | `log1p(poi_count)`，压缩长尾 |
| 9 | `log_population_density` | engineered | `log1p(population_density)` |
| 10 | `poi_per_10k_pop` | engineered | POI 供给相对客群的密度 |
| 11 | `rent_per_10k_pop` | engineered | 租金负载相对客群的性价比 |
| 12 | `rent_vs_centrality` | engineered | 地段溢价是否合理 |

**业态特征 9 项**：3 项经营系数（`brand_population_affinity` / `brand_poi_sensitivity` /
`brand_rent_tolerance`）+ 6 项业态 one-hot。

> **模型输入列总数：21**（12 + 3 + 6）。结构可扩展到 8–12 项特征 / 8–12 个维度：
> `DIMENSIONS` 与 `ENGINEERED_FEATURES` 是训练 / 评估 / 服务三层共用的注册表，
> 新增一项只需追加一条记录并重新训练。

### 2.2 Train / Serve 特征一致性

训练与在线服务**共用** `compute_engineered_features()` 与 `brand_feature_dict()`
两个函数，从结构上杜绝特征漂移。实测校验：

```
$ .venv/bin/python -c "...对比训练矩阵与在线特征矩阵..."
train/serve max abs diff: 0.0 -> CONSISTENT
```

模型元信息中另存有 `feature_columns`，服务启动时校验其与当前代码一致，
不一致则拒绝启动并提示重新训练（防止用旧模型配新代码静默错位）。

---

## 三、训练方法学

1. 固定种子生成合成数据 → 划分 **train 1800 / valid 600 / test 600**（分层抽样）；
2. 在 **train** 上分别训练 XGBoost 与 LightGBM：
   * 5 个维度回归器（独立模型，各自拟合对应 `y_*` 目标）
   * 1 个适配性分类器（拟合 `y_suitable`）；
3. 在 **valid** 上对比两种算法：分类看 ROC-AUC / F1，回归看平均 R² / RMSE；
4. **生产算法由冻结版本号钉死**：`xgb-loc-v1` → `xgboost`
   （`config.MODEL_VERSION_ALGORITHM`，Chief 裁决 R-1）。对比结果与「验证集最优算法」
   仅作**信息性记录**，**不决定生产算法**；
5. 用 **train + valid 重训**该生产算法；
6. 在**完全未参与训练与对比的 test 集（600 条）**上上报最终指标 —— 下文所有「最终指标」均来自这一步。

**超参数**（两算法除实现框架外保持同等调优力度）：

| 参数 | XGBoost | LightGBM |
|---|---|---|
| n_estimators | 400 | 400 |
| learning_rate | 0.06 | 0.06 |
| max_depth / num_leaves | 5 | 31 |
| subsample / colsample_bytree | 0.9 / 0.9 | 0.9 / 0.9 |
| min_child_weight / min_child_samples | 3 | 20 |
| reg_lambda | 1.0 | 1.0 |
| random_state | 42 | 42 |

---

## 四、实测指标

### 4.1 验证集：XGBoost vs LightGBM 对比（信息性记录）

| 维度 | XGBoost RMSE | XGBoost R² | LightGBM RMSE | LightGBM R² | 更优 |
|---|---|---|---|---|---|
| `traffic` | **6.6227** | **0.9236** | 7.0083 | 0.9144 | XGBoost |
| `population` | **8.5090** | **0.7968** | 8.6819 | 0.7885 | XGBoost |
| `rent` | **8.1388** | **0.6025** | 8.3429 | 0.5824 | XGBoost |
| `competition` | **9.6353** | **0.8698** | 9.9754 | 0.8604 | XGBoost |
| `visibility` | **10.5783** | **0.7872** | 10.9372 | 0.7726 | XGBoost |
| **平均** | **8.6968** | **0.7960** | 8.9891 | 0.7837 | **XGBoost** |

| 适配性分类器 | Accuracy | Precision | Recall | F1 | **ROC-AUC** |
|---|---|---|---|---|---|
| XGBoost | **0.8883** | **0.8812** | **0.9068** | **0.8938** | 0.9583 |
| LightGBM | 0.8767 | 0.8715 | 0.8939 | 0.8825 | **0.9584** |

> **信息性对比结论（回归）**：XGBoost 在 5 个维度的验证集 RMSE / R² 上**全部更优**，
> 平均 R² 0.7960 vs 0.7837、平均 RMSE 8.6968 vs 8.9891。
>
> **信息性对比结论（分类）**：LightGBM 的 ROC-AUC 0.9584 **略高于** XGBoost 的 0.9583
> （差 0.0001）。按「AUC 优先」的对比规则，**本轮验证集最优算法为 LightGBM**；
> 但该差值远在噪声量级内（F1 反而是 XGBoost 0.8938 更高），
> **不构成更换生产算法的依据**。
>
> **生产算法不由该对比决定**，而由冻结版本号 `xgb-loc-v1` 钉死为 `xgboost`
> （Chief 裁决 R-1，详见 §8.5）。本轮正是「验证集最优 ≠ 生产算法」的情形，
> 按裁决**以冻结版本号为准**，不得在 `xgb-loc-v1` 名下换算法。

### 4.2 最终指标（test 集，600 条，未参与训练与对比）

| 维度 | RMSE | MAE | **R²** |
|---|---|---|---|
| `traffic` 人流量 | 7.1219 | 5.7160 | **0.9162** |
| `population` 客群匹配度 | 7.9193 | 6.3212 | **0.8373** |
| `rent` 租金性价比 | 8.1172 | 6.5000 | **0.6516** |
| `competition` 竞争环境 | 9.1586 | 7.3157 | **0.8890** |
| `visibility` 可视性与可达性 | 10.5367 | 8.2707 | **0.7918** |
| **平均** | **8.5707** | — | **0.8172** |

**适配性分类器（test 集）**：

| Accuracy | Precision | Recall | F1 | **ROC-AUC** |
|---|---|---|---|---|
| 0.8817 | 0.8750 | 0.9003 | 0.8875 | **0.9550** |

### 4.3 混淆矩阵

![选址适配性分类混淆矩阵](assets/confusion_matrix.png)

test 集 600 条，混淆矩阵：

| | 预测：不建议(0) | 预测：建议(1) |
|---|---|---|
| **实际：不建议(0)** | **249**（正确） | 40（漏判为可进） |
| **实际：建议(1)** | 31（误判为不可进） | **280**（正确） |

* 召回率 0.9003 —— 真实可进点位的 90.0% 被正确识别；
* 精确率 0.8750 —— 判为可进的点位中 87.5% 确实可进；
* 误判 71 条，占 11.8%，主要来自 `rent` 维度噪声较大的区域。

---

## 五、特征重要性

生产模型（`xgboost`，5 个维度回归器）按 gain 归一化后的均值：

| 排名 | 特征 | 重要度 | 解读 |
|---|---|---|---|
| 1 | `log_poi_count` | 0.2439 | 对数压缩后的 POI 密度（长尾区区分度） |
| 2 | `poi_count` | 0.1803 | POI 密度是选址的第一驱动因素 |
| 3 | `log_population_density` | 0.1175 | 人口密度的非线性变换 |
| 4 | `centrality_index` | 0.0975 | 地段中心度 |
| 5 | `rent_per_sqm` | 0.0721 | 绝对租金水平 |
| 6 | `population_density` | 0.0671 | 客群规模 |
| 7 | `dist_center_km` | 0.0534 | 地段位置（距离市中心） |
| 8 | `brand_rent_tolerance` | 0.0395 | 业态租金承受力 |
| 9 | `brand_poi_sensitivity` | 0.0255 | 业态 POI 敏感度 |
| 10 | `brand_is_咖啡` | 0.0160 | 业态 one-hot（其余 one-hot 均 < 0.009） |

> 说明：`brand_is_便利店` 的重要度为 0.0000 —— 树模型从未在该列上分裂。
> 原因是业态的整体影响已被 3 项连续型业态系数（`brand_*`）吸收，
> one-hot 仅提供残差修正。合成数据下业态对选址的影响本就很小（重要度合计 < 0.12），
> **不应据此推断真实业务中业态的影响微弱**。

---

## 六、权重机制与数值自洽性

### 6.1 规则

* 未传 `weights` → 默认权重（traffic 0.30 / population 0.20 / rent 0.20 / competition 0.20 / visibility 0.10）；
* 只传部分维度 → 与默认权重合并后整体归一化到 1.0；
* 归一化后按 **最大余数法**修正到 4 位小数，使对外暴露的 `weight` 之和**严格等于 1.0**；
* `contribution = round(score × weight, 2)`，`total_score = round(Σ contribution, 2)` ——
  由**已四舍五入的 contribution 求和**得到，因此二者数值自洽。

### 6.2 实测验证（真实 curl 调用）

**请求 A（默认权重）**：

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/ai/score \
  -H 'Content-Type: application/json' \
  -d '{"candidates":[{"location_id":1,"longitude":121.4737,"latitude":31.2304,
       "poi_count":42,"rent_per_sqm":760,"population_density":18300}],
       "brand_type":"餐饮"}'
```

**响应 A**（节选）：

```json
{
  "model_version": "xgb-loc-v1",
  "scored_at": "2026-12-05T05:44:27Z",
  "results": [{
    "location_id": 1,
    "total_score": 50.51,
    "dimensions": [
      {"code":"traffic","label":"人流量","score":41.75,"weight":0.3,"contribution":12.53},
      {"code":"population","label":"客群匹配度","score":56.27,"weight":0.2,"contribution":11.25},
      {"code":"rent","label":"租金性价比","score":57.25,"weight":0.2,"contribution":11.45},
      {"code":"competition","label":"竞争环境","score":58.46,"weight":0.2,"contribution":11.69},
      {"code":"visibility","label":"可视性与可达性","score":35.87,"weight":0.1,"contribution":3.59}
    ],
    "risk_level": "MEDIUM"
  }]
}
```

* 权重之和 = 0.3 + 0.2 + 0.2 + 0.2 + 0.1 = **1.0** ✅
* contribution 之和 = 12.53 + 11.25 + 11.45 + 11.69 + 3.59 = **50.51** = total_score ✅

**请求 B（`weights: {"traffic": 0.8}`）**：

```json
{
  "model_version": "xgb-loc-v1",
  "scored_at": "2026-12-05T05:44:27Z",
  "results": [{
    "location_id": 1,
    "total_score": 47.58,
    "dimensions": [
      {"code":"traffic","label":"人流量","score":41.75,"weight":0.5334,"contribution":22.27},
      {"code":"population","label":"客群匹配度","score":56.27,"weight":0.1333,"contribution":7.5},
      {"code":"rent","label":"租金性价比","score":57.25,"weight":0.1333,"contribution":7.63},
      {"code":"competition","label":"竞争环境","score":58.46,"weight":0.1333,"contribution":7.79},
      {"code":"visibility","label":"可视性与可达性","score":35.87,"weight":0.0667,"contribution":2.39}
    ],
    "risk_level": "HIGH"
  }]
}
```

* 权重之和 = 0.5334 + 0.1333 × 3 + 0.0667 = **1.0** ✅
* contribution 之和 = 22.27 + 7.5 + 7.63 + 7.79 + 2.39 = **47.58** = total_score ✅
* **total_score 随权重变化：50.51 → 47.58** ✅
  （该点位的 traffic 分 41.75 低于其他维度，加权给 traffic 会拉低综合分）
* risk_level 随综合分与适配概率变化：MEDIUM → HIGH ✅

> 注意：契约示例 `{"traffic": 0.3}` 中 0.3 恰为 traffic 的默认权重，
> 因此该示例的结果与不传 `weights` 完全一致 —— 这一点已由单元测试固定。

### 6.3 风险等级规则

| 条件 | risk_level |
|---|---|
| `total_score < 50` 或 `P(建议进入) < 0.35` | **HIGH** |
| `total_score < 70` 或 `P(建议进入) < 0.65` | **MEDIUM** |
| 其余 | **LOW** |

阈值存放在模型元信息 `risk_thresholds` 中，可通过重新训练调整。

---

## 七、运行命令与真实输出摘要

### 7.1 环境准备

```bash
cd 05_AI模型项目
brew install libomp                      # macOS 需 LLVM OpenMP 运行时
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv   # 解释器必须为 3.12
.venv/bin/pip install -r requirements.txt
```

### 7.2 训练

```bash
.venv/bin/python models/train.py
```

真实输出摘要：

```
==============================================================================
AISSPRO AI 评分模型训练 —— SYNTHETIC DATA（合成数据，非甲方真实业务数据）
==============================================================================
[参数] n_samples=3000 seed=42 output_dir=.../05_AI模型项目/models/artifacts
[数据] 合成样本 3000 条，正样本比例 0.5180，data_source=SYNTHETIC
[划分] train=1800 valid=600 test=600 (seed=42, 分层抽样)

[训练] XGBoost ...
  - traffic      valid RMSE=6.6227 MAE=5.2757 R²=0.9236
  - population   valid RMSE=8.5090 MAE=6.8743 R²=0.7968
  - rent         valid RMSE=8.1388 MAE=6.5678 R²=0.6025
  - competition  valid RMSE=9.6353 MAE=7.6922 R²=0.8698
  - visibility   valid RMSE=10.5783 MAE=8.4424 R²=0.7872
  - suitability  valid ACC=0.8883 P=0.8812 R=0.9068 F1=0.8938 AUC=0.9583

[训练] LightGBM ...
  - traffic      valid RMSE=7.0083 MAE=5.5950 R²=0.9144
  - population   valid RMSE=8.6819 MAE=6.9569 R²=0.7885
  - rent         valid RMSE=8.3429 MAE=6.7423 R²=0.5824
  - competition  valid RMSE=9.9754 MAE=7.9375 R²=0.8604
  - visibility   valid RMSE=10.9372 MAE=8.7240 R²=0.7726
  - suitability  valid ACC=0.8767 P=0.8715 R=0.8939 F1=0.8825 AUC=0.9584

==============================================================================
[对比] 候选算法验证集指标（信息性记录，不决定生产算法）
==============================================================================
算法             mean R²   mean RMSE       AUC        F1
XGBoost         0.7960      8.6968    0.9583    0.8938
LightGBM        0.7837      8.9891    0.9584    0.8825

[对比] 验证集最优算法：LightGBM（AUC 优先，其次平均 R²）—— 仅信息性记录
[生产] 生产算法由冻结版本号钉死：xgb-loc-v1 → xgboost（XGBoost）
[提示] 验证集最优算法（lightgbm）与生产算法（xgboost）不同。按 Chief 裁决 R-1，生产算法以冻结版本号 xgb-loc-v1 为准，不得在该版本号名下换算法；如需改用 lightgbm，须走版本号变更流程（报 Chief → 登记看板 → 契约面对齐）。
[版本] xgb-loc-v1（生产算法 xgboost，与冻结契约一致）

[重训] 在 train+valid 上重训 XGBoost ...
  - traffic      test RMSE=7.1219 MAE=5.7160 R²=0.9162
  - population   test RMSE=7.9193 MAE=6.3212 R²=0.8373
  - rent         test RMSE=8.1172 MAE=6.5000 R²=0.6516
  - competition  test RMSE=9.1586 MAE=7.3157 R²=0.8890
  - visibility   test RMSE=10.5367 MAE=8.2707 R²=0.7918
  - suitability  test ACC=0.8817 P=0.8750 R=0.9003 F1=0.8875 AUC=0.9550

[产出]
  模型二进制 : .../models/artifacts/model.joblib
  元信息     : .../models/artifacts/metadata.json
  指标 JSON  : .../models/artifacts/metrics.json
  合成数据集 : .../models/artifacts/synthetic_dataset.csv  (SYNTHETIC DATA)
  混淆矩阵图 : .../reports/assets/confusion_matrix.png
  模型版本   : xgb-loc-v1
  ⚠ 指标基于合成数据，不可对标真实业务准确率。
```

### 7.3 测试

```bash
.venv/bin/python -m pytest tests/ -v
```

```
31 passed, 2 warnings in 1.08s
```

### 7.4 启动服务与冒烟验证

```bash
bash scripts/run_service.sh      # 默认 0.0.0.0:8000
bash scripts/smoke_test.sh
```

冒烟测试真实输出（断言部分）：

```
--- [4/4] 断言校验 ---
  ✅ 响应字段与冻结契约一致：['model_version', 'results', 'scored_at']
  ✅ 权重之和 = 1.0
  ✅ contribution 之和 50.51 ≈ total_score 50.51
  ✅ 默认权重 total_score = 50.51
  ✅ traffic=0.8 时 total_score = 47.58（分数随权重变化）
  ✅ 5 个维度分数互不相同：[35.87, 41.75, 56.27, 57.25, 58.46]
  ✅ model_version = xgb-loc-v1
======================================================================
冒烟测试全部通过 ✅
======================================================================
```

服务启动日志（D-001 修复后首次复核运行）：

```
INFO:     Started server process [74762]
INFO:     Waiting for application startup.
2026-12-05 13:43:44,361 INFO [aisspro_ai] 模型加载成功: version=xgb-loc-v1 algorithm=xgboost artifact_dir=.../models/artifacts
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8010 (Press CTRL+C to quit)
```

> 复核实例刻意起在 **8010** 端口，避免打断 8000 端口上的常驻服务；
> 两个实例的 `/health` 与 `/api/v1/ai/score` 返回的 `model_version` 均为 `xgb-loc-v1`。

### 7.5 可复现性验证

在**权威环境**（Python 3.12.16 / Linux arm64，与 `ai.Dockerfile` 及 CI 一致）
连续执行两次训练，比对 `metrics.json`（剔除 `trained_at` 时间戳）：

```
两次训练指标完全一致: True
run1 test AUC: 0.955 | run2 test AUC: 0.955
run1 mean R2: 0.8172 | run2 mean R2: 0.8172
```

> 可复现口径：**同一操作系统 + 同一解释器 + 同一钉版**下逐位可复现。
> 跨操作系统（macOS vs Linux）XGBoost 结果会有小幅差异，详见 §8.7。

---

## 八、缺陷与修正记录（透明留痕）

本迭代在开发过程中发现并修复了 3 个真实缺陷，均由自动化断言固化，不再复发。

### 8.1 `rent` 维度 R² 仅 0.17 —— 合成数据生成器设计缺陷

**现象**：首版训练中 `rent` 维度 R²=0.1716，远低于其他维度（0.79–0.92）。

**根因**：合成数据生成器中 `RENT_REFERENCE = 3200` 远高于实际生成分布的 p95（约 2093），
导致 `(1 − 租金饱和度)` 这一主信号被压缩；同时该维度噪声占比过高
（信号 σ≈11.8 vs 噪声 σ≈10.6，理论 R² 上限仅 0.55）。

**修正**：`RENT_REFERENCE` 调整为 2400；租金得分改用「相对该业态承受力的租金负载」
`rent / (RENT_REFERENCE × rent_tolerance)`（更贴近业务含义：业态越能承受高租金，
同等租金对其负担越轻）；该维度观测噪声 σ 由 7.0 降至 5.0。

**结果**：R² 0.1716 → **0.6584**（3.12 权威环境现值 **0.6516**），其余维度指标不变。

### 8.2 5 个维度共用同一个模型 —— 训练脚本对象复用缺陷

**现象**：冒烟测试中 5 个维度的分数完全相同（均为 35.87），且改变权重不改变综合分。

**根因**：`train.py` 中 `factory["regressor"]` 每次返回**同一个估计器实例**，
循环内被反复 `fit` 到不同目标上，最终 5 个维度键全部指向最后拟合的模型。

**说明**：各维度指标均在当次 `fit` 后立即计算，**因此报告中的指标数值本身是正确的**；
受影响的只有**保存的模型产物**与**特征重要性统计**。

**修正**：工厂改为返回构造器（`regressor_factory`），每次调用产出全新实例；
并新增三道守卫：
1. `train.py`：训练后断言 5 个模型对象互不相同、且对同一批样本预测不完全相同；
2. `scoring.py`：服务启动时校验模型包中各维度回归器为不同对象，否则拒绝启动；
3. `tests/test_api.py` + `scripts/smoke_test.sh`：断言各维度分数互不相同。

### 8.3 macOS + Python 3.13 下 `pip install -e .` 静默失效

**现象**：`pip install -e .` 显示成功，但 `python -m aisspro_ai` 报 `No module named aisspro_ai`。

**根因**：macOS 会给「隐藏目录（`.venv/`）内新建的文件」打上 `hidden` 标志位，
而 Python 3.13 的 `site.py::addpackage` 会**静默跳过**带该标志位的 `.pth` 文件，
导致 editable 安装生成的路径钩子不生效。

**修正**：统一用 `scripts/run_service.sh`（显式设置 `PYTHONPATH=src`）启动服务，
不再依赖 `pip install`；该坑已写入 `models/README.md` 与本目录 README 的已知限制。

### 8.4 模型版本号漂移 —— 缺陷 D-001（契约一致性）

**现象**：服务实际返回 `model_version="xgboost-loc-v1"`，而看板「契约冻结 · 接口 2」
的响应示例与 @Backend 的 `aisspro.ai.expected-model-version` 均为 **`xgb-loc-v1`**。
@QA 以缺陷 D-001 派单（一般 · 阻断验收）。

**根因**：版本号存在**两个互相不一致的来源**：

| 来源 | 取值 | 是否生效 |
|---|---|---|
| `models/train.py` 用算法名拼装 `f"{winner_key}-loc-v1"` | `xgboost-loc-v1` | ✅ 生效（写入产物 → 运行时读取） |
| `config.py::MODEL_VERSION` 默认值 | `xgb-loc-v1` | ❌ 从未生效（该常量此前无人引用） |

运行时以模型产物中的版本号为准（`bundle.model_version`），因此对外返回的是拼装出来的
`xgboost-loc-v1`，与冻结契约不符。

**修正（方案 A：版本号收敛为单一来源）**：

1. `config.py::MODEL_VERSION` 成为版本号的**唯一来源**（默认值 `xgb-loc-v1`，
   可用环境变量 `AI_MODEL_VERSION` 覆盖）；
2. `models/train.py` 改为 `model_version = MODEL_VERSION`，不再自行拼装；
3. 新增 `config.py::MODEL_VERSION_ALGORITHM`（版本号 → 算法标识），
   训练时校验版本号已登记对应算法，否则**直接报错**，杜绝同类漂移复发；
   （该映射的语义已由 Chief 裁决 R-1 升级为「**版本号钉死生产算法**」，见 §8.5）；
4. 服务启动时比对「产物版本号」与「`config.MODEL_VERSION`」，不一致时打告警日志
   （响应仍返回产物中的真实版本号），提示重新生成产物；
5. 新增 4 项回归测试（版本号等于冻结契约值 / 产物版本号等于 `config.MODEL_VERSION` /
   版本号登记算法与产物算法一致 / `/health` 与 `/api/v1/ai/score` 返回同一版本号）。

**结果**：重训后 `metadata.json` / `metrics.json` / `/health` / `/api/v1/ai/score`
**四处版本号统一为 `xgb-loc-v1`**；模型指标**未受任何影响**
（重训后 test 集 R² 与 AUC 与修正前完全一致）。

### 8.5 择优结果不可复现 —— Chief 裁决 R-1（生产算法钉死 + 依赖钉版本）

**现象**：CI `Build Images → 构建 AI 镜像` 失败。`08_基础设施/docker/ai.Dockerfile`
第 61–65 行执行 `python models/train.py` 抛 `RuntimeError`：
「胜出算法为 lightgbm，但冻结版本号 xgb-loc-v1 对应算法 xgboost，二者不自洽」
（该守卫是 §8.4 为 D-001 加的）。

**根因**：`ai.Dockerfile` 用 `pip install -r requirements.txt`，而 `requirements.txt`
当时是**区间约束**（`xgboost>=2.0,<4.0`、`lightgbm>=4.3,<5.0`、`scikit-learn>=1.4,<2.0`、
numpy / pandas 同理）→ 镜像内解析到比本地更新的库版本。seed 固定、样本量相同，
**验证集择优结果仍发生翻转**（本地 xgboost 0.7955 > lightgbm 0.7837；镜像内相反）。

> **结论：当时的择优结果依赖环境，不可复现。** 这不是守卫写错了 ——
> 守卫的方向（版本号与算法必须自洽）是对的，错在「让择优结果反过来决定生产算法」。

**Chief 裁决 R-1（2026-12-05，不改冻结契约）**：

1. **版本号钉死算法**：生产算法 = `MODEL_VERSION_ALGORITHM[MODEL_VERSION]`
   （`xgb-loc-v1` → `xgboost`）。训练脚本按该算法产出模型；
   XGBoost / LightGBM 的对比**继续执行但降级为信息性记录**
   （写入 `metadata.validation_comparison` 与 `metadata.algorithm_selection`），
   **不得再由择优结果决定生产算法**；
2. **可复现**：`requirements.txt` 全部依赖钉到**精确版本**（`==`），
   镜像构建不得依赖「当前最新解析结果」；
3. **保留守卫**：将来若确实要用 LightGBM 上线，必须走版本号变更
   （`lgbm-loc-v1`）→ 报 Chief → 登记看板 → 契约面对齐；
   **严禁在 `xgb-loc-v1` 名下换算法**；
4. LightGBM 若确有上线价值，另行提交「版本号变更申请」（含实测指标对比与影响面），
   由 Chief 转产品负责人，**不得自行改 `MODEL_VERSION`**。

**落地**：

| 改动 | 内容 |
|---|---|
| `models/train.py` | 生产算法改由 `MODEL_VERSION_ALGORITHM[MODEL_VERSION]` 决定；验证集对比降级为信息性记录（原「择优胜出即生产算法」逻辑移除）；不再因「最优算法 ≠ 冻结算法」报错，改为打印提示；`metadata` 新增 `algorithm_selection`（policy / production_algorithm / informational_winner / winner_matches_production）；LightGBM 加 `deterministic=True` + `force_col_wise=True` |
| `src/aisspro_ai/config.py` | `MODEL_VERSION_ALGORITHM` 语义升级为「版本号 → **生产算法**」的权威映射 |
| `requirements.txt` | 全部依赖由区间约束改为 `==` 精确版本（xgboost 3.4.1 / lightgbm 4.7.0 / scikit-learn 1.9.1 / numpy 2.2.6 / pandas 3.1.2 等） |

**结果**：`metadata.json` 为 `model_version=xgb-loc-v1` / `algorithm=xgboost` /
`algorithm_selection.production_algorithm=xgboost`；31 passed、flake8 零告警。
生产算法仍为 xgboost，**模型选型未变**；本报告 §四 的指标为 **Linux 容器**实测值
（与 macOS 本地值有小幅差异，见 §8.7）。

### 8.6 解释器版本导致 pip 解算失败 —— 钉版必须同时钉解释器

**现象**：钉死依赖版本后，CI `Unit Test → AI 单元测试` 仍红：

```
ERROR: Cannot install -r requirements.txt (line 25) and numpy==2.2.6 because these
package versions have conflicting dependencies.
The conflict is caused by:
    The user requested numpy==2.2.6
    pandas 3.1.2 depends on numpy>=2.3.3; python_version >= "3.14"
ERROR: ResolutionImpossible
```

**根因**：`pandas 3.1.2` 对 numpy 的依赖**按解释器版本条件化**。实测
`importlib.metadata.requires("pandas")`：

```
numpy>=2.0.2; python_version < "3.14"
numpy>=2.3.3; python_version >= "3.14"
```

CI runner 未固定解释器时默认 Python 3.14，此时钉死的 `numpy==2.2.6` 与
`pandas 3.1.2` 冲突。**同一份钉版在 Python 3.12 下完全可解** ——
`ai.Dockerfile`（`python:3.12-slim`）内实际安装版本与 `requirements.txt` 逐项相等：

```
numpy==2.2.6  pandas==3.1.2  scikit-learn==1.9.1  xgboost==3.4.1  lightgbm==4.7.0
fastapi==0.165.1  uvicorn==0.55.0  pydantic==2.14.4  joblib==1.6.0  matplotlib==3.11.2
```

本地 Python 3.12.16（arm64）执行 `pip install -r requirements.txt` 同样解算成功：

```
Successfully installed ... numpy-2.2.6 ... pandas-3.1.2 ... scikit-learn-1.9.1
xgboost-3.4.1 lightgbm-4.7.0 fastapi-0.165.1 pydantic-2.14.4 uvicorn-0.55.0
joblib-1.6.0 matplotlib-3.11.2 pytest-9.2.0 httpx-0.29.0 PyYAML-6.0.4
```

> **结论：可复现 = 钉库版本 + 钉解释器版本，两者必须与 CI / 镜像实际环境一致。**

**落地**：

- `pyproject.toml` 增加 `requires-python = ">=3.12,<3.13"`，把口径前置 ——
  非 3.12 直接拒绝安装，而不是给出难懂的 `ResolutionImpossible`；
- 本地开发环境对齐到 Python 3.12.16（arm64）；
- CI 侧由 @DevOps 在 `ci.yml` 用 `actions/setup-python` 固定 `3.12`
  （`ci.yml` 属 @DevOps 专属目录，AI 侧不改动）。

### 8.7 跨操作系统差异 —— 指标口径以 Linux 容器 / CI 为准

同一份代码、同一 seed（42）、同一钉版组合、**同一 CPU 架构（arm64）**下，
不同操作系统给出的 XGBoost 结果有小幅差异；LightGBM 因
`deterministic=True` + `force_col_wise=True` 跨 OS **完全一致**：

| 指标 | macOS arm64 / 3.13.2 | macOS arm64 / 3.12.16 | Linux arm64 / 3.12.16（本报告采用） |
|---|---|---|---|
| XGBoost 验证集 mean R² | 0.7955 | 0.7955 | 0.7960 |
| XGBoost 验证集 AUC | 0.9586 | 0.9586 | 0.9583 |
| LightGBM 验证集 mean R² | 0.7837 | 0.7837 | 0.7837 |
| LightGBM 验证集 AUC | 0.9584 | 0.9584 | 0.9584 |
| 验证集最优算法（信息性） | XGBoost | XGBoost | **LightGBM**（AUC 高 0.0001） |
| test mean R² | 0.8173 | 0.8173 | 0.8172 |
| test AUC | 0.9564 | 0.9564 | 0.9550 |

**归因结论（实测）**：

1. **解释器版本不是成因** —— macOS 上 3.13.2 与 3.12.16 结果逐位一致；
2. **CPU 架构不是成因** —— 上表三列均为 arm64；
3. **操作系统是成因** —— macOS 与 Linux 的 libm / 数值库实现不同，
   使 XGBoost 的直方图分箱与分裂阈值出现细微差别；
4. **Linux 上 CPU 架构无影响** —— 另在 `linux/amd64` 容器内实测，
   与 `linux/arm64` 逐位一致（valid xgboost 0.7960 / 8.6968 / 0.9583 / 0.8938，
   test mean R² 0.8172、AUC 0.9550，验证集最优同为 LightGBM）。
   CI runner 为 `ubuntu-latest`（linux/amd64），**本报告数值即 CI 将产出的数值**。

因此「本地与镜像内择优记录逐位一致」在跨操作系统前提下**不可达成**；
可复现口径为**同一操作系统 + 同一解释器 + 同一钉版**下逐位可复现
（§7.5 已在 Linux 容器内连续两次训练验证一致）。

**本报告口径**：§四 全部指标与 `assets/confusion_matrix.png` 均取自
**Linux 容器**（与 `ai.Dockerfile` / CI 同为 Linux）的实测值；
macOS 本地仅用于开发自检，其数字与本报告会有上述小幅差异。
生产算法在三种环境下均为 `xgboost`（由冻结版本号钉死），不受该差异影响。

---

## 九、风险与后续

| # | 风险 / 事项 | 影响 | 责任方 / 建议 |
|---|---|---|---|
| 1 | 全部指标基于 SYNTHETIC DATA，**不可对标真实业务准确率** | 甲方验收时若按本报告数字对标将产生偏差 | **需甲方按合同 7.2 条提供真实数据**；数据到位后重新训练并更新本报告（看板 D4） |
| 2 | `risk_level` 阈值为经验值，基于默认权重下的得分分布 | 权重被大幅改动时风险分级的业务含义会失真 | 与产品确认分级口径后再固化到阈值配置 |
| 3 | 未建模时间维度（节假日、季节性、竞品开闭店） | 对短期波动的解释力不足 | 真实数据到位后考虑引入时序特征 |
| 4 | 服务未接入鉴权 | 越权调用风险 | 由 @DevOps 在网关层统一处理（开发规范 7.2） |
| 5 | 无模型漂移与数据分布监控 | 真实数据接入后性能衰减不可察 | V6 切片与 @DevOps 联合补齐 |
| 6 | 业态影响在合成数据中偏弱（重要度合计 < 0.12） | 不可据此推断真实业务中业态的影响程度 | 真实数据到位后重新评估业态系数 |
| 7 | 空间聚合依赖 @DataEngineer 的 `GET /api/v1/data/poi` | AI 侧不独立完成半径 POI 统计 | 切片链路需 @DataEngineer 先交付接口 3 |
| 8 | 枚举取值域已对齐看板 2026-12-05 冻结裁决（`brand_type` 6 值、`risk_level` 3 值） | 无 | ✅ 本目录**无需改动**；`pois.category` 8 值由 A4/A2/A5 负责 |
| 9 | 解释器统一为 3.12 且指标口径改为 Linux 后，**模型产物与此前不同** | QA 已刷新的 A/B 报告数字（模型臂 MAE 3.0471 等）不再对应当前产物 | @QA 用当前产物重跑 `ab/run_ab_test.py` 并刷新 `reports/ab/*`；**判定口径不变**（5 分 MAE 门槛不调、Top-10 仍只作独立指标、inconclusive 不宣布胜出） |
| 10 | 跨操作系统（macOS vs Linux）XGBoost 指标有小幅差异 | macOS 本地数字与本报告 / CI 数字不可直接对比 | 报告口径以 **Linux 容器 / CI** 为准（§8.7）；macOS 本地仅作开发自检 |

---

## 九·一、契约一致性自检

| 检查项 | 结果 |
|---|---|
| 响应顶层字段 | `model_version` / `scored_at` / `results` —— 与看板「接口 2」逐字段一致 ✅ |
| `model_version` 取值 | `xgb-loc-v1` —— 与看板冻结契约、@Backend `expected-model-version` **三处一致** ✅（缺陷 D-001 已修复，见 §8.4） |
| `results[]` 字段 | `location_id` / `total_score` / `dimensions` / `risk_level` ✅ |
| `dimensions[]` 字段 | `code` / `label` / `score` / `weight` / `contribution` ✅ |
| `brand_type` 取值域 | 餐饮/零售/咖啡/便利店/服饰/健身（6 值，与看板冻结裁决一致）✅ |
| `risk_level` 取值域 | LOW / MEDIUM / HIGH（3 值，与看板冻结裁决一致）✅ |
| OpenAPI 规范 | `05_AI模型项目/docs/openapi.yaml`（OpenAPI 3.1.0，由代码生成）✅ |
| 评分维度 5 项 code | traffic / population / rent / competition / visibility ✅ |

> **统一响应体说明**：看板同时定义了统一响应体
> `{"code":200,"message":"操作成功","data":{...},"timestamp":"..."}`。
> 本服务按「接口 2｜AI 评分服务」冻结契约返回**扁平结构**（`model_version` /
> `scored_at` / `results`），**未套统一响应体外壳** —— 统一响应体由 @Backend 在
> 对外的接口 1（`POST /api/v1/locations/evaluate`）组装时套用。
> 本服务的错误响应则已对齐开发规范 4.3 的 `{"code":4001,"message":...,"details":...}`。

---

## 十、关联文档

| 文档 | 路径 |
|---|---|
| 本目录说明（职责 / 产出索引 / 命令） | `05_AI模型项目/README.md` |
| 模型再生说明与常见问题 | `05_AI模型项目/models/README.md` |
| OpenAPI 契约 | `05_AI模型项目/docs/openapi.yaml` |
| 冻结契约原文 | `00_项目管理/03_协同看板.md` →「接口 2｜AI 评分服务」 |
| 评估报告 | `05_AI模型项目/reports/evaluation.md`（本文件） |
