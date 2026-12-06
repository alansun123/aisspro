"""pytest 全局配置：契约接口面用例的模型产物兜底。

``tests/test_api.py`` 通过模块级 ``pytest.mark.skipif(not bundle_exists(), ...)``
判断模型产物是否存在，该条件在 **收集期（测试模块导入时）** 求值；session 级
fixture 在收集之后才执行，来不及阻止跳过。因此「产物缺失则现场训练」必须放在
本文件的 **模块顶层** —— conftest 先于同目录测试模块导入（Chief 裁决 2026-12-06）。

默认 **不** 触发训练，避免本地 ``--collect-only`` 等命令意外跑一次训练；
仅当显式设置环境变量 ``AISSPRO_AUTO_TRAIN=1`` 时启用（CI 使用）。

训练产物与报告资源全部写入 ``config.ARTIFACT_DIR``（已被 .gitignore 排除），
**不会覆盖已提交的** ``reports/assets/confusion_matrix.png`` —— 该图按 Chief
裁决采用 Linux 口径数值，本地或 CI 的兜底训练不得覆盖它。
"""

import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aisspro_ai.artifacts import bundle_exists  # noqa: E402
from aisspro_ai.config import ARTIFACT_DIR  # noqa: E402

#: 自动训练开关，仅取值为 ``1`` 时启用
AUTO_TRAIN = os.environ.get("AISSPRO_AUTO_TRAIN", "").strip() == "1"


def auto_train(artifact_dir: Path) -> None:
    """模型产物缺失时调用 ``models/train.py`` 现场训练。

    产物与报告资源都写入 ``artifact_dir``，不触碰已提交的
    ``reports/assets/confusion_matrix.png``。

    Args:
        artifact_dir: 模型产物目录，同时作为混淆矩阵等报告资源的输出目录。

    Raises:
        subprocess.CalledProcessError: 训练脚本非零退出时抛出，使收集期直接
            失败，避免契约接口面用例被静默跳过。
    """
    print(
        f"[conftest] 未找到模型产物，AISSPRO_AUTO_TRAIN=1 → 现场训练到 {artifact_dir}",
        flush=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(PROJECT_DIR / "models" / "train.py"),
            "--output-dir",
            str(artifact_dir),
            "--report-asset-dir",
            str(artifact_dir),
        ],
        cwd=str(PROJECT_DIR),
        check=True,
    )


if AUTO_TRAIN and not bundle_exists():
    auto_train(ARTIFACT_DIR)
