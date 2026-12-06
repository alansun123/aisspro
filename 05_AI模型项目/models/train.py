#!/usr/bin/env python3
"""
训练脚本：按冻结版本号钉死的生产算法产出模型包，并记录 XGBoost vs LightGBM 的信息性对比。

.. warning::
   **SYNTHETIC DATA**
   本脚本使用 :mod:`aisspro_ai.synthetic_data` 生成的**合成数据**训练与评估。
   甲方真实业务数据尚未提供，所有指标仅证明方法学与工程链路可用，
   **不可对标真实业务准确率**。

用法::

    cd 05_AI模型项目
    python models/train.py                       # 默认 3000 样本 / seed=42
    python models/train.py --n-samples 5000 --seed 42
    python models/train.py --output-dir models/artifacts

方法学
------
1. 用固定 seed 生成合成数据集（``SYNTHETIC DATA``）。
2. 固定 seed 划分 train / valid / test（60% / 20% / 20%）。
3. 在 train 上分别训练 XGBoost 与 LightGBM（5 个维度回归器 + 1 个适配性分类器）。
4. 在 valid 上对比两者：回归看 RMSE / R²，分类看 F1 / ROC-AUC。
   **该对比仅作信息性记录，不决定生产算法。**
5. 生产算法由冻结版本号钉死（``MODEL_VERSION_ALGORITHM[MODEL_VERSION]``），
   用 train+valid 重训该算法，在**未参与训练与对比的 test 集**上报最终指标。
6. 产出模型包、指标 JSON、混淆矩阵图与特征重要性。

算法选型口径（Chief 裁决 R-1，2026-12-05）
----------------------------------------
版本号 ``xgb-loc-v1`` 由看板冻结契约钉死，**生产算法 = 该版本号登记的算法**
（``xgb-loc-v1`` → ``xgboost``）。此前由验证集择优结果决定生产算法，
在依赖版本漂移时择优结果会翻转（CI 镜像内解析到更新的库版本，lightgbm 反超），
导致同一 seed 下本地与镜像结论不一致、构建失败。

因此：**择优不得反过来覆盖冻结版本号**。若将来确实要用 LightGBM 上线，
必须走版本号变更（``lgbm-loc-v1``）→ 报 Chief → 登记看板 → 契约面对齐，
**严禁在 ``xgb-loc-v1`` 名下换算法**。
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# 允许直接以 `python models/train.py` 运行，无需先安装包
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import numpy as np  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split  # noqa: E402

from aisspro_ai.artifacts import ModelBundle, save_bundle, utc_now_iso  # noqa: E402
from aisspro_ai.config import (  # noqa: E402
    DEFAULT_ARTIFACT_DIR,
    MODEL_VERSION,
    MODEL_VERSION_ALGORITHM,
    RANDOM_SEED,
)
from aisspro_ai.features import (  # noqa: E402
    DEFAULT_WEIGHTS,
    DIMENSIONS,
    FEATURE_COLUMNS,
    dimension_spec_as_dicts,
    feature_spec_as_dicts,
)
from aisspro_ai.scoring import DEFAULT_RISK_THRESHOLDS  # noqa: E402
from aisspro_ai.synthetic_data import (  # noqa: E402
    SYNTHETIC_SOURCE,
    build_training_frame,
    generate_synthetic_dataset,
)

#: 固定并行线程数，保证结果可复现
N_JOBS = 4


# --------------------------------------------------------------------------------------
# 模型工厂
# --------------------------------------------------------------------------------------


def build_xgboost(seed: int) -> Dict[str, Any]:
    """构造 XGBoost 回归器与分类器的**工厂**。

    返回的是构造器（factory）而非实例：每次调用都必须得到一个全新的估计器对象，
    否则各维度的模型会互相覆盖（曾导致 5 个维度共用同一个模型）。

    Args:
        seed: 随机种子。

    Returns:
        含 "display_name" / "regressor_factory" / "classifier_factory" 的字典。
    """
    from xgboost import XGBClassifier, XGBRegressor

    common = {
        "n_estimators": 400,
        "max_depth": 5,
        "learning_rate": 0.06,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "min_child_weight": 3,
        "reg_lambda": 1.0,
        "random_state": seed,
        "n_jobs": N_JOBS,
        "tree_method": "hist",
        "verbosity": 0,
    }
    return {
        "display_name": "XGBoost",
        "regressor_factory": lambda: XGBRegressor(objective="reg:squarederror", **common),
        "classifier_factory": lambda: XGBClassifier(
            objective="binary:logistic", eval_metric="logloss", **common
        ),
    }


def build_lightgbm(seed: int) -> Dict[str, Any]:
    """构造 LightGBM 回归器与分类器的**工厂**。

    Args:
        seed: 随机种子。

    Returns:
        含 "display_name" / "regressor_factory" / "classifier_factory" 的字典。
    """
    from lightgbm import LGBMClassifier, LGBMRegressor

    common = {
        "n_estimators": 400,
        "num_leaves": 31,
        "learning_rate": 0.06,
        "max_depth": -1,
        "subsample": 0.9,
        "subsample_freq": 1,
        "colsample_bytree": 0.9,
        "min_child_samples": 20,
        "reg_lambda": 1.0,
        "random_state": seed,
        "n_jobs": N_JOBS,
        # 可复现：固定 seed + 固定线程数下，强制列式直方图并开启 deterministic，
        # 使本地与镜像内（不同平台 / 不同依赖版本解析结果）得到一致的训练结果。
        "deterministic": True,
        "force_col_wise": True,
        "verbose": -1,
    }
    return {
        "display_name": "LightGBM",
        "regressor_factory": lambda: LGBMRegressor(**common),
        "classifier_factory": lambda: LGBMClassifier(**common),
    }


# --------------------------------------------------------------------------------------
# 评估
# --------------------------------------------------------------------------------------


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """计算回归指标。

    Args:
        y_true: 真实值。
        y_pred: 预测值。

    Returns:
        含 rmse / mae / r2 的字典。
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mae = float(np.mean(np.abs(y_true - y_pred)))
    return {
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def classification_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, proba: np.ndarray
) -> Dict[str, Any]:
    """计算分类指标与混淆矩阵。

    Args:
        y_true: 真实标签。
        y_pred: 预测标签。
        proba: P(正类) 概率。

    Returns:
        含 accuracy / precision / recall / f1 / roc_auc / confusion_matrix 的字典。
    """
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, proba)), 4),
        "confusion_matrix": matrix.tolist(),
        "labels": [0, 1],
    }


def feature_importance(models: Dict[str, Any], feature_names: List[str]) -> List[Dict[str, Any]]:
    """汇总多个回归模型的特征重要度（按 gain 归一化后取均值）。

    Args:
        models: 维度 code → 回归模型。
        feature_names: 特征列名列表。

    Returns:
        按重要度降序排列的字典列表。
    """
    accum = np.zeros(len(feature_names), dtype=float)
    for model in models.values():
        importances = getattr(model, "feature_importances_", None)
        if importances is None:
            continue
        accum += np.asarray(importances, dtype=float)
    total = accum.sum()
    if total <= 0:
        return [{"feature": name, "importance": 0.0} for name in feature_names]
    accum = accum / total
    order = np.argsort(accum)[::-1]
    return [
        {"feature": feature_names[int(i)], "importance": round(float(accum[int(i)]), 6)}
        for i in order
    ]


#: matplotlib 中文字体候选路径（按优先级）
CJK_FONT_CANDIDATES = (
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
)


def configure_cjk_font() -> bool:
    """为 matplotlib 配置中文字体。

    Returns:
        找到并启用中文字体返回 True，否则返回 False（图表回退为英文标签）。
    """
    import matplotlib
    from matplotlib import font_manager

    for path in CJK_FONT_CANDIDATES:
        if not Path(path).exists():
            continue
        try:
            font_manager.fontManager.addfont(path)
            name = font_manager.FontProperties(fname=path).get_name()
        except Exception:  # noqa: BLE001 - 字体不可用时继续尝试下一个
            continue
        matplotlib.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
        matplotlib.rcParams["axes.unicode_minus"] = False
        return True
    return False


def save_confusion_matrix(matrix: List[List[int]], path: Path) -> None:
    """把混淆矩阵绘制为 PNG。

    若系统存在中文字体则使用中文标签，否则回退为英文标签，避免出现豆腐块。

    Args:
        matrix: 二维混淆矩阵。
        path: 输出图片路径。
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    has_cjk = configure_cjk_font()
    if has_cjk:
        xticks = ["实际：不建议(0)", "实际：建议(1)"]
        yticks = ["预测：不建议(0)", "预测：建议(1)"]
        title = "选址适配性分类混淆矩阵 (SYNTHETIC DATA)"
        xlabel, ylabel = "实际标签", "预测标签"
    else:
        xticks = ["Actual: Not suitable (0)", "Actual: Suitable (1)"]
        yticks = ["Pred: Not suitable (0)", "Pred: Suitable (1)"]
        title = "Site-suitability classification confusion matrix (SYNTHETIC DATA)"
        xlabel, ylabel = "Actual label", "Predicted label"

    array = np.asarray(matrix, dtype=int)
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    im = ax.imshow(array, cmap="Blues")
    ax.set_xticks([0, 1], xticks)
    ax.set_yticks([0, 1], yticks)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    for i in range(array.shape[0]):
        for j in range(array.shape[1]):
            ax.text(
                j,
                i,
                str(array[i, j]),
                ha="center",
                va="center",
                fontsize=15,
                color="white" if array[i, j] > array.max() / 2 else "#1f2937",
            )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    """解析命令行参数。

    Returns:
        解析后的参数对象。
    """
    parser = argparse.ArgumentParser(description="训练选址评分模型（SYNTHETIC DATA）")
    parser.add_argument("--n-samples", type=int, default=3000, help="合成样本数量，默认 3000")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="随机种子，默认 42")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_ARTIFACT_DIR,
        help=f"模型产物目录，默认 {DEFAULT_ARTIFACT_DIR}",
    )
    parser.add_argument(
        "--report-asset-dir",
        type=Path,
        # Chief 裁决（2026-12-06）：默认值不得指向仓库内已提交的 reports/assets ——
        # 那里是按 Linux 口径生成的混淆矩阵基准图，本机裸跑一次训练就会把它覆盖成
        # macOS 口径。默认改为与产物同目录（models/artifacts，整目录已 gitignore）。
        default=DEFAULT_ARTIFACT_DIR,
        help=(
            "评估报告资源目录（混淆矩阵图等）。默认与产物同目录（models/artifacts，"
            "已 gitignore）；仅在需要刷新已提交的 Linux 基准图时显式传 reports/assets"
        ),
    )
    parser.add_argument("--test-size", type=float, default=0.20, help="测试集占比，默认 0.20")
    parser.add_argument("--valid-size", type=float, default=0.20, help="验证集占比，默认 0.20")
    return parser.parse_args()


def main() -> None:
    """执行训练与评估全流程。"""
    args = parse_args()
    seed = args.seed
    print("=" * 78)
    print("AISSPRO AI 评分模型训练 —— SYNTHETIC DATA（合成数据，非甲方真实业务数据）")
    print("=" * 78)
    print(f"[参数] n_samples={args.n_samples} seed={seed} output_dir={args.output_dir}")

    # —— 1. 生成合成数据 ——
    dataset = generate_synthetic_dataset(n_samples=args.n_samples, seed=seed)
    frame = build_training_frame(dataset)
    print(
        f"[数据] 合成样本 {len(frame)} 条，正样本比例 {frame['y_suitable'].mean():.4f}，"
        f"data_source={SYNTHETIC_SOURCE}"
    )

    # —— 2. 划分数据集（先划分索引，再按索引取数据，保证特征与标签严格对齐）——
    x = frame[list(FEATURE_COLUMNS)].to_numpy(dtype=float)
    y_suitable = frame["y_suitable"].to_numpy(dtype=int)
    targets = {
        spec.target_column: frame[spec.target_column].to_numpy(dtype=float) for spec in DIMENSIONS
    }

    idx_all = np.arange(len(frame))
    idx_train, idx_temp = train_test_split(
        idx_all,
        test_size=args.test_size + args.valid_size,
        random_state=seed,
        stratify=y_suitable,
    )
    valid_ratio = args.valid_size / (args.test_size + args.valid_size)
    idx_valid, idx_test = train_test_split(
        idx_temp,
        test_size=1 - valid_ratio,
        random_state=seed,
        stratify=y_suitable[idx_temp],
    )

    x_train, x_valid, x_test = x[idx_train], x[idx_valid], x[idx_test]
    y_train, y_valid, y_test = y_suitable[idx_train], y_suitable[idx_valid], y_suitable[idx_test]
    y_train_dim = {k: v[idx_train] for k, v in targets.items()}
    y_valid_dim = {k: v[idx_valid] for k, v in targets.items()}
    y_test_dim = {k: v[idx_test] for k, v in targets.items()}

    print(
        f"[划分] train={len(x_train)} valid={len(x_valid)} test={len(x_test)} "
        f"(seed={seed}, 分层抽样)"
    )

    # —— 3. 训练并对比两种算法（对比仅作信息性记录）——
    factories = {"xgboost": build_xgboost(seed), "lightgbm": build_lightgbm(seed)}
    comparison: Dict[str, Any] = {}

    for algo, factory in factories.items():
        print(f"\n[训练] {factory['display_name']} ...")
        reg_models: Dict[str, Any] = {}
        reg_metrics: Dict[str, Any] = {}
        for spec in DIMENSIONS:
            model = factory["regressor_factory"]()
            model.fit(x_train, y_train_dim[spec.target_column])
            reg_models[spec.code] = model
            pred = model.predict(x_valid)
            reg_metrics[spec.code] = regression_metrics(y_valid_dim[spec.target_column], pred)
            m = reg_metrics[spec.code]
            print(
                f"  - {spec.code:<12} valid RMSE={m['rmse']:.4f} "
                f"MAE={m['mae']:.4f} R²={m['r2']:.4f}"
            )

        clf = factory["classifier_factory"]()
        clf.fit(x_train, y_train)
        valid_pred = clf.predict(x_valid)
        valid_proba = clf.predict_proba(x_valid)[:, 1]
        clf_metrics = classification_metrics(y_valid, valid_pred, valid_proba)
        print(
            f"  - suitability  valid ACC={clf_metrics['accuracy']:.4f} "
            f"P={clf_metrics['precision']:.4f} R={clf_metrics['recall']:.4f} "
            f"F1={clf_metrics['f1']:.4f} AUC={clf_metrics['roc_auc']:.4f}"
        )

        mean_r2 = float(np.mean([reg_metrics[spec.code]["r2"] for spec in DIMENSIONS]))
        mean_rmse = float(np.mean([reg_metrics[spec.code]["rmse"] for spec in DIMENSIONS]))
        comparison[algo] = {
            "display_name": factory["display_name"],
            "regression": reg_metrics,
            "classification": clf_metrics,
            "mean_r2": round(mean_r2, 4),
            "mean_rmse": round(mean_rmse, 4),
            "models": reg_models,
            "classifier": clf,
        }

    # —— 4. 生产算法由冻结版本号钉死；验证集对比仅作信息性记录 ——
    # Chief 裁决 R-1：择优结果依赖库的版本解析（本地与镜像内可翻转），
    # 不可复现，故不得由择优覆盖冻结版本号。
    model_version = MODEL_VERSION
    production_algorithm = MODEL_VERSION_ALGORITHM.get(model_version)
    if production_algorithm is None:
        raise RuntimeError(
            f"版本号 {model_version} 未登记在 MODEL_VERSION_ALGORITHM 中，"
            "请先在 aisspro_ai/config.py 登记该版本号对应的算法标识"
        )
    if production_algorithm not in factories:
        raise RuntimeError(
            f"版本号 {model_version} 登记的生产算法 {production_algorithm} 未在训练脚本中实现，"
            f"已实现：{sorted(factories)}"
        )

    print("\n" + "=" * 78)
    print("[对比] 候选算法验证集指标（信息性记录，不决定生产算法）")
    print("=" * 78)
    header = f"{'算法':<12}{'mean R²':>10}{'mean RMSE':>12}{'AUC':>10}{'F1':>10}"
    print(header)
    for algo, result in comparison.items():
        print(
            f"{result['display_name']:<12}"
            f"{result['mean_r2']:>10.4f}"
            f"{result['mean_rmse']:>12.4f}"
            f"{result['classification']['roc_auc']:>10.4f}"
            f"{result['classification']['f1']:>10.4f}"
        )

    informational_winner = max(
        comparison.items(),
        key=lambda item: (
            item[1]["classification"]["roc_auc"],
            item[1]["mean_r2"],
            -item[1]["mean_rmse"],
        ),
    )[0]
    production_result = comparison[production_algorithm]
    print(
        f"\n[对比] 验证集最优算法：{comparison[informational_winner]['display_name']}"
        "（AUC 优先，其次平均 R²）—— 仅信息性记录"
    )
    print(
        f"[生产] 生产算法由冻结版本号钉死：{model_version} → "
        f"{production_algorithm}（{production_result['display_name']}）"
    )
    if informational_winner != production_algorithm:
        print(
            f"[提示] 验证集最优算法（{informational_winner}）与生产算法（{production_algorithm}）不同。"
            f"按 Chief 裁决 R-1，生产算法以冻结版本号 {model_version} 为准，"
            f"不得在该版本号名下换算法；如需改用 {informational_winner}，"
            "须走版本号变更流程（报 Chief → 登记看板 → 契约面对齐）。"
        )

    # —— 5. 用 train+valid 重训生产算法，在 test 上报最终指标 ——
    x_refit = np.vstack([x_train, x_valid])
    y_refit = np.concatenate([y_train, y_valid])
    refit_targets = {
        spec.target_column: np.concatenate(
            [y_train_dim[spec.target_column], y_valid_dim[spec.target_column]]
        )
        for spec in DIMENSIONS
    }
    factory = factories[production_algorithm]
    final_reg: Dict[str, Any] = {}
    final_reg_metrics: Dict[str, Any] = {}
    print(f"\n[重训] 在 train+valid 上重训 {production_result['display_name']} ...")
    for spec in DIMENSIONS:
        model = factory["regressor_factory"]()
        model.fit(x_refit, refit_targets[spec.target_column])
        final_reg[spec.code] = model
        pred = model.predict(x_test)
        final_reg_metrics[spec.code] = regression_metrics(y_test_dim[spec.target_column], pred)
        m = final_reg_metrics[spec.code]
        print(f"  - {spec.code:<12} test RMSE={m['rmse']:.4f} MAE={m['mae']:.4f} R²={m['r2']:.4f}")

    # 守卫：5 个维度的模型必须是 5 个不同的对象，且预测结果不应完全相同
    distinct_ids = {id(model) for model in final_reg.values()}
    if len(distinct_ids) != len(final_reg):
        raise RuntimeError("维度模型对象重复：训练脚本为每个维度返回了同一个估计器实例")
    probe = x_test[:50]
    probe_preds = np.array([model.predict(probe) for model in final_reg.values()])
    if np.allclose(probe_preds, probe_preds[0]):
        raise RuntimeError("各维度模型对同一批样本给出完全相同的预测，训练产物异常")

    final_clf = factory["classifier_factory"]()
    final_clf.fit(x_refit, y_refit)
    test_pred = final_clf.predict(x_test)
    test_proba = final_clf.predict_proba(x_test)[:, 1]
    final_clf_metrics = classification_metrics(y_test, test_pred, test_proba)
    print(
        f"  - suitability  test ACC={final_clf_metrics['accuracy']:.4f} "
        f"P={final_clf_metrics['precision']:.4f} R={final_clf_metrics['recall']:.4f} "
        f"F1={final_clf_metrics['f1']:.4f} AUC={final_clf_metrics['roc_auc']:.4f}"
    )

    importance = feature_importance(final_reg, list(FEATURE_COLUMNS))
    print("\n[特征重要性] Top 10（生产模型各维度 gain 归一化均值）")
    for item in importance[:10]:
        print(f"  {item['feature']:<26} {item['importance']:.4f}")

    # —— 6. 产出模型包 ——
    # 版本号取自 config.MODEL_VERSION（唯一来源），生产算法取自
    # MODEL_VERSION_ALGORITHM[MODEL_VERSION]（Chief 裁决 R-1：版本号钉死算法，
    # 择优结果不得反过来覆盖冻结版本号）。
    # 修复缺陷 D-001：此前版本号由算法名拼装（xgboost-loc-v1），
    # 与看板冻结契约及 A2 的 expected-model-version（xgb-loc-v1）不一致。
    print(f"[版本] {model_version}（生产算法 {production_algorithm}，与冻结契约一致）")
    metadata: Dict[str, Any] = {
        "model_version": model_version,
        "algorithm": production_algorithm,
        "algorithm_display_name": production_result["display_name"],
        "algorithm_selection": {
            "policy": "pinned_by_model_version",
            "pinned_by": "aisspro_ai.config.MODEL_VERSION_ALGORITHM",
            "production_algorithm": production_algorithm,
            "informational_winner": informational_winner,
            "winner_matches_production": informational_winner == production_algorithm,
            "note": (
                "生产算法由冻结版本号钉死；validation_comparison 与 informational_winner "
                "仅作信息性记录，不决定生产算法（Chief 裁决 R-1）。"
                "如需更换生产算法须走版本号变更流程。"
            ),
        },
        "trained_at": utc_now_iso(),
        "seed": seed,
        "n_samples": int(args.n_samples),
        "training_data_source": SYNTHETIC_SOURCE,
        "data_source_label": "SYNTHETIC DATA",
        "feature_columns": list(FEATURE_COLUMNS),
        "feature_specs": feature_spec_as_dicts(),
        "dimension_specs": dimension_spec_as_dicts(),
        "default_weights": DEFAULT_WEIGHTS,
        "risk_thresholds": DEFAULT_RISK_THRESHOLDS,
        "split": {"train": len(x_train), "valid": len(x_valid), "test": len(x_test)},
        "validation_comparison": {
            algo: {
                "display_name": result["display_name"],
                "mean_r2": result["mean_r2"],
                "mean_rmse": result["mean_rmse"],
                "regression": result["regression"],
                "classification": result["classification"],
            }
            for algo, result in comparison.items()
        },
        "test_metrics": {
            "regression": final_reg_metrics,
            "classification": final_clf_metrics,
            "mean_r2": round(
                float(np.mean([final_reg_metrics[s.code]["r2"] for s in DIMENSIONS])), 4
            ),
            "mean_rmse": round(
                float(np.mean([final_reg_metrics[s.code]["rmse"] for s in DIMENSIONS])), 4
            ),
        },
        "feature_importance": importance,
    }

    bundle = ModelBundle(regressors=final_reg, classifier=final_clf, metadata=metadata)
    output_dir = Path(args.output_dir)
    model_path = save_bundle(bundle, output_dir)
    dataset.to_csv(output_dir / "synthetic_dataset.csv", index=False, encoding="utf-8")

    asset_dir = Path(args.report_asset_dir)
    cm_path = asset_dir / "confusion_matrix.png"
    committed_assets = (Path(__file__).resolve().parents[1] / "reports" / "assets").resolve()
    if asset_dir.resolve() == committed_assets:
        print(
            "  ⚠ 正在覆盖仓库内已提交的 reports/assets/confusion_matrix.png"
            "（显式 --report-asset-dir；该图按 Chief 裁决采用 Linux 口径）"
        )
    save_confusion_matrix(final_clf_metrics["confusion_matrix"], cm_path)

    metrics_path = output_dir / "metrics.json"
    metrics_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    print("\n" + "=" * 78)
    print("[产出]")
    print("=" * 78)
    print(f"  模型二进制 : {model_path}")
    print(f"  元信息     : {output_dir / 'metadata.json'}")
    print(f"  指标 JSON  : {metrics_path}")
    print(f"  合成数据集 : {output_dir / 'synthetic_dataset.csv'}  (SYNTHETIC DATA)")
    print(f"  混淆矩阵图 : {cm_path}")
    print(f"  模型版本   : {model_version}")
    print("  ⚠ 指标基于合成数据，不可对标真实业务准确率。")


if __name__ == "__main__":
    main()
