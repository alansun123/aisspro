"""密钥与产出物安全检查。

验收标准：密钥不出现在任何提交文件中。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SECRET_ENV_VARS = ("AMAP_API_KEY", "BAIDU_API_KEY", "NBS_API_KEY")
#: 形如 32 位以上的十六进制串（典型的真实 API Key 形态）
HEX_SECRET_PATTERN = re.compile(r"\b[0-9a-fA-F]{32,}\b")
#: 代码中直接给密钥变量赋值的写法（必须只通过 os.getenv 读取）
ASSIGN_PATTERN = re.compile(r"(AMAP_API_KEY|BAIDU_API_KEY|NBS_API_KEY)\s*=\s*[\"'][^\"']+[\"']")

SCAN_SUFFIXES = (".py", ".sql", ".json", ".yml", ".yaml", ".toml", ".cfg", ".ini")


def _iter_source_files(project_root: Path):
    """遍历需扫描的源文件。"""
    for path in project_root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix not in SCAN_SUFFIXES:
            continue
        parts = set(path.parts)
        if parts & {"__pycache__", ".venv", "venv", ".pytest_cache", "data"}:
            continue
        yield path


def test_no_api_key_hardcoded_in_code(project_root: Path) -> None:
    """代码中不得硬编码密钥字面量。"""
    offenders = []
    for path in _iter_source_files(project_root):
        content = path.read_text(encoding="utf-8", errors="ignore")
        if ASSIGN_PATTERN.search(content):
            offenders.append(str(path.relative_to(project_root)))
    assert not offenders, f"以下文件疑似硬编码密钥: {offenders}"


def test_no_secret_like_literals(project_root: Path) -> None:
    """不得出现形似真实密钥的长十六进制串。"""
    offenders = []
    for path in _iter_source_files(project_root):
        content = path.read_text(encoding="utf-8", errors="ignore")
        if HEX_SECRET_PATTERN.search(content):
            offenders.append(str(path.relative_to(project_root)))
    assert not offenders, f"以下文件疑似包含密钥字面量: {offenders}"


def test_secrets_are_read_from_environment(project_root: Path) -> None:
    """适配层必须通过 os.getenv 读取密钥。"""
    source = (project_root / "src" / "sources" / "base.py").read_text(encoding="utf-8")
    assert "os.getenv" in source
    assert "_secret(" in source


def test_gitignore_blocks_env_files(project_root: Path) -> None:
    """本地 .gitignore 必须排除 .env。"""
    gitignore = (project_root / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert not (project_root / ".env").exists(), "仓库内不得存在 .env 文件"


def test_root_env_example_has_empty_keys(repo_root: Path) -> None:
    """根目录 .env.example 的密钥必须留空（模板不得含真实密钥）。"""
    env_example = repo_root / ".env.example"
    assert env_example.is_file()
    content = env_example.read_text(encoding="utf-8")
    for name in SECRET_ENV_VARS:
        for line in content.splitlines():
            if line.strip().startswith(f"{name}="):
                value = line.split("=", 1)[1].strip()
                assert value == "", f"{name} 在 .env.example 中不应预填值"


def test_fixture_data_declares_synthetic(project_root: Path) -> None:
    """合成数据文件必须带 SYNTHETIC DATA 声明。"""
    fixtures = project_root / "data" / "fixtures"
    if not fixtures.is_dir():
        pytest.skip("尚未生成合成数据")
    for path in fixtures.glob("*.csv"):
        header = path.read_text(encoding="utf-8").splitlines()[0]
        assert "SYNTHETIC DATA" in header, f"{path.name} 缺少合成数据声明"


def test_docs_state_fixture_is_not_real(project_root: Path) -> None:
    """文档必须声明合成数据非真实数据。"""
    dictionary = (project_root / "docs" / "data-dictionary.md").read_text(encoding="utf-8")
    assert "SYNTHETIC DATA" in dictionary
    assert "FIXTURE" in dictionary
