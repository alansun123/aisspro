"""pytest 全局配置与公共夹具。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="session")
def project_root() -> Path:
    """数据工程层根目录。"""
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """仓库根目录。"""
    return REPO_ROOT


@pytest.fixture(scope="session")
def fixture_dir(project_root: Path) -> Path:
    """仓库内已生成的合成数据目录。"""
    return project_root / "data" / "fixtures"


@pytest.fixture()
def temp_fixture_dir(tmp_path: Path):
    """临时合成数据目录（生成器输出目标）。"""
    target = tmp_path / "fixtures"
    target.mkdir(parents=True, exist_ok=True)
    return target
