# 模型目录说明

> **SYNTHETIC DATA**：本目录下的模型使用**可复现合成数据**训练。
> 甲方真实业务数据（品牌历史门店 / 成交 / 租金）截至 Sprint 1 尚未提供，
> 模型指标仅证明方法学与工程链路可用，**不可对标真实业务准确率**。

---

## 一、为什么模型二进制不在 Git 里

模型二进制（`*.joblib` / `*.pkl` / `*.onnx`）体积大、不可 diff、且与
Python / scikit-learn / XGBoost 的具体版本强相关，提交入库后极易出现
「仓库里的模型与本机代码不匹配」的静默故障。

因此本项目**只入库生成模型的代码与配置，不入库模型本身**：

| 规则 | 位置 | 效果 |
|---|---|---|
| `*.joblib` `*.pkl` `*.onnx` `*.pt` … | 根 `.gitignore` | 所有模型二进制不入库 |
| `models/artifacts/` | 本目录 `../.gitignore` | 整个产物目录不入库（含合成数据集与指标 JSON） |

入库的是**可复现的生成过程**，而非生成结果。

---

## 二、一条命令重新生成

```bash
cd 05_AI模型项目
.venv/bin/python models/train.py
```

该命令会**端到端**完成下列全部动作：

1. 用固定随机种子（默认 `seed=42`）生成 3000 条**合成候选点位**（SYNTHETIC DATA）；
2. 划分 train / valid / test（60% / 20% / 20%，分层抽样）；
3. 分别训练 **XGBoost** 与 **LightGBM**（5 个维度回归器 + 1 个适配性分类器）；
4. 在验证集上对比两种算法（AUC 优先，其次回归平均 R²）—— **仅信息性记录**；
5. 按**冻结版本号钉死的生产算法**（`xgb-loc-v1` → `xgboost`）用 train+valid 重训，
   在**未参与训练与对比的 test 集**上报最终指标；
6. 产出模型包、指标 JSON、合成数据集与混淆矩阵图。

> **生产算法不由择优决定**（Chief 裁决 R-1）：验证集最优算法与生产算法可能不同，
> 一律以 `config.MODEL_VERSION_ALGORITHM[MODEL_VERSION]` 为准；
> 更换生产算法须走版本号变更流程（报 Chief → 登记看板 → 契约面对齐）。

常用参数：

```bash
# 只重写产物目录（默认行为，不会碰 reports/assets）
.venv/bin/python models/train.py --n-samples 5000 --seed 42

# 仅在需要刷新已提交的 Linux 基准图时显式指定（会覆盖 reports/assets/confusion_matrix.png）
.venv/bin/python models/train.py --output-dir models/artifacts --report-asset-dir reports/assets
```

> **`--report-asset-dir` 的默认值是产物目录 `models/artifacts/`，不是 `reports/assets/`**
> （Chief 裁决 2026-12-06）。
> `reports/assets/confusion_matrix.png` 是按 **Linux 口径**生成的基准图并已入库；本机
> （macOS）裸跑一次训练会得到 macOS 口径的数值，若默认写进 `reports/assets/` 就会
> **静默覆盖基准图**。因此本地复跑训练**只重写产物目录**，不改动 `reports/assets` 的
> Linux 基准图；确需刷新基准图时必须显式传参，且应在 **Linux 容器**内执行。
> 显式指向 `reports/assets` 时脚本会打印 `⚠ 正在覆盖仓库内已提交的 …` 提示。

### 产物清单（默认目录 `models/artifacts/`）

| 文件 | 说明 | 入库 |
|---|---|---|
| `model.joblib` | 模型二进制（5 个维度回归器 + 适配性分类器） | ❌ 已 gitignore |
| `metadata.json` | 模型元信息：版本、算法、特征规格、指标、风险阈值、特征重要性 | ❌ 已 gitignore |
| `metrics.json` | 与 `metadata.json` 同源的评估指标快照 | ❌ 已 gitignore |
| `synthetic_dataset.csv` | 本次训练所用的合成数据集（`data_source=SYNTHETIC`） | ❌ 已 gitignore |
| `confusion_matrix.png` | 混淆矩阵图（**默认写入产物目录**） | ❌ 已 gitignore |
| `../reports/assets/confusion_matrix.png` | 混淆矩阵图 **Linux 口径基准图**，仅在显式传 `--report-asset-dir` 时刷新 | ✅ 入库 |

> `metadata.json` 中的 `feature_columns` 会被服务端用于校验模型与代码的一致性；
> 若特征列与当前代码不符，服务会拒绝启动并提示重新训练，避免静默错位。

---

## 三、目录结构

```
05_AI模型项目/
├── models/
│   ├── train.py                  # 训练 + 算法对比（信息性）+ 产生产物（唯一入口）
│   ├── README.md                 # 本文件
│   └── artifacts/                # 产物目录（已 gitignore，一条命令再生）
├── src/aisspro_ai/
│   ├── features.py               # 特征工程 + 评分维度注册表
│   ├── synthetic_data.py         # 合成数据生成（SYNTHETIC DATA）
│   ├── models_artifacts.py → artifacts.py  # 模型持久化
│   ├── scoring.py                # 权重归一化 / 维度分解 / 风险等级
│   ├── schemas.py                # 请求响应模型（对齐冻结契约）
│   └── app.py                    # FastAPI 应用
└── reports/evaluation.md         # 评估报告（实测指标）
```

---

## 四、换用真实数据时怎么做

甲方数据到位后（合同第 7.2 条），只需替换数据来源，**模型代码与服务代码不需要改动**：

1. 在 `src/aisspro_ai/synthetic_data.py` 中新增一个真实数据读取函数，
   返回与 `generate_synthetic_dataset()` **相同的列结构**（原始属性 + 5 个 `y_*` 标签 + `y_suitable`）；
2. 在 `models/train.py` 中把数据生成调用替换为真实数据读取；
3. 把 `metadata.json` 中的 `training_data_source` 由 `SYNTHETIC` 改为 `LIVE`；
4. 重新执行 `python models/train.py`，并同步更新 `reports/evaluation.md` 中的数据来源声明。

---

## 五、常见问题

### `XGBoostError: libxgboost.dylib could not be loaded ... libomp.dylib`

macOS 上 XGBoost / LightGBM 依赖 LLVM OpenMP 运行时。

```bash
brew install libomp
```

若使用 **Anaconda/miniconda 的 Python**，注意 conda 自带的 `libomp.dylib`
可能与 wheel 期望的符号版本不匹配（报 `Symbol not found: ___kmpc_dispatch_deinit`）。
此时改用 Homebrew 的 Python 创建虚拟环境：

```bash
brew install libomp
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 训练报 `No module named aisspro_ai`

训练脚本已内置 `sys.path` 注入，正常无需安装。若从其他目录调用，请用绝对路径：

```bash
cd 05_AI模型项目 && .venv/bin/python models/train.py
```

### 端口被占用

```bash
AI_SERVICE_PORT=8010 .venv/bin/python -m aisspro_ai
```

### 服务启动但 `/health` 返回 `degraded`

说明模型产物缺失或特征列与代码不一致，按提示重新执行 `python models/train.py`。
