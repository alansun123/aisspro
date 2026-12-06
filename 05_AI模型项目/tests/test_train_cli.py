"""训练脚本命令行默认值测试（防止误覆盖已提交的 Linux 基准图）。

Chief 裁决（2026-12-06）：``--report-asset-dir`` 的默认值**不得**指向仓库内
已提交的 ``reports/assets/`` —— 那里是按 Linux 口径生成的混淆矩阵基准图，
本机裸跑一次训练就会把它覆盖成 macOS 口径。默认值必须与产物同目录
（``models/artifacts/``，整目录已 gitignore）。

运行::

    cd 05_AI模型项目 && .venv/bin/python -m pytest tests/test_train_cli.py -v
"""

import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_DIR / "models"
if str(MODELS_DIR) not in sys.path:
    sys.path.insert(0, str(MODELS_DIR))

import train  # noqa: E402
from aisspro_ai.config import DEFAULT_ARTIFACT_DIR  # noqa: E402

#: 仓库内已提交的报告资源目录（Linux 口径基准图所在）
COMMITTED_ASSETS = (PROJECT_DIR / "reports" / "assets").resolve()


@pytest.fixture(name="default_args")
def _default_args(monkeypatch):
    """以空命令行解析参数，得到全部默认值。

    Args:
        monkeypatch: pytest 提供的 ``sys.argv`` 替换夹具。

    Returns:
        解析后的 ``argparse.Namespace``。
    """
    monkeypatch.setattr(sys, "argv", ["train.py"])
    return train.parse_args()


def test_report_asset_dir_defaults_to_artifact_dir(default_args):
    """``--report-asset-dir`` 默认应与产物同目录。"""
    assert Path(default_args.report_asset_dir) == DEFAULT_ARTIFACT_DIR


def test_default_report_asset_dir_is_not_committed_assets(default_args):
    """默认报告资源目录不得是、也不得落在已提交的 ``reports/assets`` 之内。"""
    default_dir = Path(default_args.report_asset_dir).resolve()
    assert default_dir != COMMITTED_ASSETS
    assert COMMITTED_ASSETS not in default_dir.parents


def test_report_asset_dir_can_be_overridden_explicitly(monkeypatch):
    """显式传参时仍可指向 ``reports/assets``（用于刷新已提交的 Linux 基准图）。"""
    monkeypatch.setattr(sys, "argv", ["train.py", "--report-asset-dir", str(COMMITTED_ASSETS)])
    args = train.parse_args()
    assert Path(args.report_asset_dir).resolve() == COMMITTED_ASSETS
