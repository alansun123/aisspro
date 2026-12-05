"""pytest 全局配置与公共夹具。

集成测试约定（CI 友好）
----------------------
* 集成用例统一打 ``@pytest.mark.integration``（marker 已在 ``pyproject.toml`` 注册）。
* 连接信息解析顺序：

  - PostGIS：``POSTGIS_TEST_DSN`` > ``POSTGRES_HOST``/``POSTGRES_PORT``/
    ``POSTGRES_DB``/``POSTGRES_USER``/``POSTGRES_PASSWORD``（与 CI job env 同名）；
  - Redis：``REDIS_TEST_URL`` > ``REDIS_URL`` > ``REDIS_HOST``/``REDIS_PORT``/
    ``REDIS_DB``/``REDIS_PASSWORD``。

* **严格模式**：当命令行显式带 ``-m integration``（CI 的 Integration Test 步骤即如此），
  未配置数据库 / Redis 属于**配置错误**，用 ``pytest.fail`` 显式失败，
  绝不允许「全部 skip 后退出码 0」的静默空跑；
  同时若 ``-m integration`` 选中数为 0，直接抛 ``UsageError`` 拒绝零用例通过。
* 默认全量运行（无 ``-m``）时，缺少外部服务则 skip，保证开发机无数据库也能跑单测。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, List

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

#: 集成用例 marker 名
INTEGRATION_MARKER = "integration"


# ---------------------------------------------------------------------------
# 连接信息解析（只读环境变量，不加载仓库 .env，保证 CI 行为确定）
# ---------------------------------------------------------------------------
def resolve_postgis_dsn() -> str:
    """解析 PostGIS 测试连接串。

    Returns:
        DSN 字符串；未配置任何连接信息时返回空串。
    """
    explicit = os.getenv("POSTGIS_TEST_DSN", "").strip()
    if explicit:
        return explicit
    host = os.getenv("POSTGRES_HOST", "").strip()
    if not host:
        return ""
    port = os.getenv("POSTGRES_PORT", "5432").strip()
    database = os.getenv("POSTGRES_DB", "aisspro").strip()
    user = os.getenv("POSTGRES_USER", "aisspro").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")
    auth = f"{user}:{password}" if password else user
    return f"postgresql://{auth}@{host}:{port}/{database}"


def resolve_redis_url() -> str:
    """解析 Redis 测试连接串。

    Returns:
        Redis URL；未配置任何连接信息时返回空串。
    """
    for name in ("REDIS_TEST_URL", "REDIS_URL"):
        explicit = os.getenv(name, "").strip()
        if explicit:
            return explicit
    host = os.getenv("REDIS_HOST", "").strip()
    if not host:
        return ""
    port = os.getenv("REDIS_PORT", "6379").strip()
    database = os.getenv("REDIS_DB", "0").strip()
    password = os.getenv("REDIS_PASSWORD", "")
    auth = f":{password}@" if password else ""
    return f"redis://{auth}{host}:{port}/{database}"


def integration_explicitly_requested(config: pytest.Config) -> bool:
    """判断本次运行是否显式以 ``-m integration`` 请求集成用例。"""
    markexpr = (config.getoption("-m", default="") or "").strip()
    return INTEGRATION_MARKER in markexpr


def pytest_collection_modifyitems(config: pytest.Config, items: List[Any]) -> None:
    """零用例保护：显式请求集成用例却一条都没选中时，直接失败。

    pytest 在「选中数为 0」时本就以退出码 5 失败，此处再显式拦截一次，
    目的是把「禁止零用例空跑通过」写进代码，而非依赖隐式行为。
    """
    if not integration_explicitly_requested(config):
        return
    selected = [item for item in items if item.get_closest_marker(INTEGRATION_MARKER)]
    if not selected:
        raise pytest.UsageError(
            "显式以 -m integration 运行，但未选中任何集成用例；"
            "集成测试步骤必须真实执行用例，拒绝零用例通过。"
        )


# ---------------------------------------------------------------------------
# 公共夹具
# ---------------------------------------------------------------------------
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


@pytest.fixture(scope="session")
def postgis_dsn(request: pytest.FixtureRequest) -> str:
    """PostGIS 测试连接串。

    Raises:
        pytest.fail: 显式 ``-m integration`` 运行但未配置连接（配置错误，禁止静默 skip）。
    """
    dsn = resolve_postgis_dsn()
    if dsn:
        return dsn
    if integration_explicitly_requested(request.config):
        pytest.fail(
            "显式以 -m integration 运行，但未配置 PostGIS 连接；"
            "请设置 POSTGIS_TEST_DSN，或 POSTGRES_HOST/POSTGRES_PORT/POSTGRES_DB/"
            "POSTGRES_USER/POSTGRES_PASSWORD。集成用例必须真实执行，不允许跳过。"
        )
    pytest.skip("未配置 PostGIS 连接（POSTGIS_TEST_DSN / POSTGRES_HOST），跳过集成用例")


@pytest.fixture(scope="session")
def redis_url(request: pytest.FixtureRequest) -> str:
    """Redis 测试连接串。

    Raises:
        pytest.fail: 显式 ``-m integration`` 运行但未配置连接（配置错误，禁止静默 skip）。
    """
    url = resolve_redis_url()
    if url:
        return url
    if integration_explicitly_requested(request.config):
        pytest.fail(
            "显式以 -m integration 运行，但未配置 Redis 连接；"
            "请设置 REDIS_TEST_URL / REDIS_URL，或 REDIS_HOST/REDIS_PORT。"
            "集成用例必须真实执行，不允许跳过。"
        )
    pytest.skip("未配置 Redis 连接（REDIS_TEST_URL / REDIS_HOST），跳过集成用例")
