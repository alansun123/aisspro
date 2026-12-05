"""
模型产物持久化（模型二进制不入库，可一键再生）。

产物结构（默认目录 ``05_AI模型项目/models/artifacts/``）::

    models/artifacts/
    ├── model.joblib        # 模型二进制（*.joblib 已被根 .gitignore 排除）
    ├── metadata.json       # 模型元信息（版本、特征规格、指标、阈值）
    └── synthetic_dataset.csv   # 本次训练使用的合成数据集（SYNTHETIC DATA）

``models/README.md`` 给出一条命令的再生方法。
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import joblib

from .config import ARTIFACT_DIR

#: 模型二进制文件名
MODEL_FILENAME = "model.joblib"

#: 元信息文件名
METADATA_FILENAME = "metadata.json"

#: 合成数据集文件名
DATASET_FILENAME = "synthetic_dataset.csv"


@dataclass
class ModelBundle:
    """评分模型包。

    Attributes:
        regressors: 维度 code → 回归模型（输入特征矩阵，输出该维度 0–100 得分）。
        classifier: 适配性分类器（输入特征矩阵，输出 P(建议进入)）。
        metadata: 模型元信息（版本、算法、特征规格、指标、风险阈值等）。
    """

    regressors: Dict[str, Any]
    classifier: Any
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def model_version(self) -> str:
        """返回模型版本号。

        Returns:
            metadata 中的 model_version；缺失时返回 "unknown"。
        """
        return str(self.metadata.get("model_version", "unknown"))

    @property
    def algorithm(self) -> str:
        """返回选中的算法标识。

        Returns:
            metadata 中的 algorithm；缺失时返回 "unknown"。
        """
        return str(self.metadata.get("algorithm", "unknown"))

    @property
    def feature_columns(self):
        """返回模型输入列顺序。

        Returns:
            metadata 中的 feature_columns 元组；缺失时返回空元组。
        """
        return tuple(self.metadata.get("feature_columns", ()))


def artifact_paths(artifact_dir: Optional[Path] = None):
    """返回产物目录下的三个关键文件路径。

    Args:
        artifact_dir: 产物目录，None 时使用默认目录。

    Returns:
        (模型二进制路径, 元信息路径, 合成数据集路径)。
    """
    base = Path(artifact_dir) if artifact_dir else ARTIFACT_DIR
    return (
        base / MODEL_FILENAME,
        base / METADATA_FILENAME,
        base / DATASET_FILENAME,
    )


def save_bundle(bundle: ModelBundle, artifact_dir: Optional[Path] = None) -> Path:
    """保存模型包到磁盘。

    Args:
        bundle: 待保存的模型包。
        artifact_dir: 产物目录，None 时使用默认目录。

    Returns:
        模型二进制文件路径。
    """
    model_path, meta_path, _ = artifact_paths(artifact_dir)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"regressors": bundle.regressors, "classifier": bundle.classifier},
        model_path,
        compress=3,
    )
    meta_path.write_text(
        json.dumps(bundle.metadata, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return model_path


def load_bundle(artifact_dir: Optional[Path] = None) -> ModelBundle:
    """从磁盘加载模型包。

    Args:
        artifact_dir: 产物目录，None 时使用默认目录。

    Returns:
        加载完成的模型包。

    Raises:
        FileNotFoundError: 模型二进制或元信息不存在时抛出。
    """
    model_path, meta_path, _ = artifact_paths(artifact_dir)
    if not model_path.exists():
        raise FileNotFoundError(
            f"未找到模型产物 {model_path}；请先运行 `python models/train.py` 生成"
        )
    if not meta_path.exists():
        raise FileNotFoundError(f"未找到模型元信息 {meta_path}")

    payload = joblib.load(model_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return ModelBundle(
        regressors=payload["regressors"],
        classifier=payload["classifier"],
        metadata=metadata,
    )


def bundle_exists(artifact_dir: Optional[Path] = None) -> bool:
    """判断产物是否齐备。

    Args:
        artifact_dir: 产物目录，None 时使用默认目录。

    Returns:
        模型二进制与元信息都存在时返回 True。
    """
    model_path, meta_path, _ = artifact_paths(artifact_dir)
    return model_path.exists() and meta_path.exists()


def utc_now_iso() -> str:
    """返回当前 UTC 时间戳（ISO8601）。

    Returns:
        形如 ``2026-12-05T10:00:00Z`` 的时间戳字符串。
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
