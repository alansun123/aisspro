"""数据工程层配置。

原则
----
1. **密钥只走环境变量**：本模块从环境变量或 ``.env`` 文件读取密钥，代码与文档中
   不出现任何明文密钥；:func:`mask_secret` 用于日志脱敏。
2. **切真实源只改 .env**：适配层的 ``available()`` 依据环境变量是否存在决定走 LIVE
   还是 FIXTURE，业务代码无需改动。
3. **配置只读**：:func:`get_settings` 返回不可变配置对象，便于测试注入。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:  # pragma: no cover - 依赖缺失时退化为手写解析
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

#: ``06_数据工程`` 目录
BASE_DIR = Path(__file__).resolve().parent.parent
#: 仓库根目录（``06_数据工程`` 的上两级）
PROJECT_ROOT = BASE_DIR.parent.parent

#: 数据目录（raw / tmp 由 .gitignore 排除，fixtures 纳入版本管理以便多 Agent 联调）
DATA_DIR = BASE_DIR / "data"
FIXTURE_DIR = DATA_DIR / "fixtures"
#: PostGIS DDL 目录（数据层建表脚本，Backend 转写为 Flyway 迁移）
DDL_DIR = BASE_DIR / "db" / "ddl"
#: JSON Schema 目录（数据契约）
SCHEMA_DIR = BASE_DIR / "schemas"

#: 合成数据默认随机种子（与根目录 .env.example 的 FIXTURE_RANDOM_SEED 保持一致）
DEFAULT_FIXTURE_SEED = 20261205
#: 合成数据快照日期（固定值，保证两次运行产出完全一致）
FIXTURE_SNAPSHOT_DATE = "2026-12-05"

#: 合成数据统一标识，出现在文件头、数据行与接口响应中
SYNTHETIC_DATA_TAG = "SYNTHETIC DATA"
#: 合成数据来源标识（写入 ``source`` 字段与响应 ``data_source`` 字段）
FIXTURE_SOURCE_CODE = "FIXTURE"


def load_env_file(path: Optional[Path] = None) -> Optional[Path]:
    """加载仓库根目录的 ``.env`` 文件（若存在）。

    Args:
        path: ``.env`` 文件路径，默认取仓库根目录下的 ``.env``。

    Returns:
        实际加载的文件路径；未找到或依赖缺失时返回 ``None``。
    """
    env_path = Path(path) if path else PROJECT_ROOT / ".env"
    if not env_path.is_file():
        return None
    if load_dotenv is not None:
        load_dotenv(env_path, override=False)
        return env_path
    _parse_env_file(env_path)  # pragma: no cover - 仅在无 python-dotenv 时触发
    return env_path


def _parse_env_file(path: Path) -> None:  # pragma: no cover - 兜底实现
    """极简 ``.env`` 解析（无 python-dotenv 时的兜底）。"""
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def mask_secret(value: Optional[str], keep: int = 4) -> str:
    """将密钥脱敏为 ``****abcd`` 形式，用于日志输出。"""
    if not value:
        return "<empty>"
    if len(value) <= keep:
        return "*" * len(value)
    return f"{'*' * 4}{value[-keep:]}"


@dataclass(frozen=True)
class Settings:
    """数据工程层只读配置快照。"""

    amap_api_key: str = ""
    baidu_api_key: str = ""
    nbs_api_key: str = ""
    fixture_seed: int = DEFAULT_FIXTURE_SEED
    fixture_snapshot_date: str = FIXTURE_SNAPSHOT_DATE
    fixture_dir: Path = FIXTURE_DIR
    data_dir: Path = DATA_DIR
    ddl_dir: Path = DDL_DIR
    schema_dir: Path = SCHEMA_DIR
    database_url: str = ""
    postgis_schema: str = "public"
    request_timeout_seconds: int = 10

    @property
    def has_amap_key(self) -> bool:
        """是否配置了高德密钥。"""
        return bool(self.amap_api_key)

    @property
    def has_baidu_key(self) -> bool:
        """是否配置了百度密钥。"""
        return bool(self.baidu_api_key)

    @property
    def has_nbs_key(self) -> bool:
        """是否配置了国家统计局密钥。"""
        return bool(self.nbs_api_key)

    @property
    def has_any_live_key(self) -> bool:
        """是否至少配置了一个外部数据源密钥。"""
        return bool(self.amap_api_key or self.baidu_api_key or self.nbs_api_key)


def _build_database_url() -> str:
    """从环境变量拼装 PostgreSQL 连接串（优先使用 ``DATABASE_URL``）。"""
    explicit = os.getenv("DATABASE_URL", "").strip()
    if explicit:
        return explicit
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    database = os.getenv("POSTGRES_DB", "aisspro")
    user = os.getenv("POSTGRES_USER", "aisspro")
    password = os.getenv("POSTGRES_PASSWORD", "")
    auth = f"{user}:{password}" if password else user
    return f"postgresql://{auth}@{host}:{port}/{database}"


def get_settings(refresh: bool = False) -> Settings:
    """读取当前环境配置。

    Args:
        refresh: 为 ``True`` 时强制重新读取环境变量（测试用）。

    Returns:
        :class:`Settings` 不可变配置对象。
    """
    load_env_file()
    try:
        seed = int(os.getenv("FIXTURE_RANDOM_SEED", str(DEFAULT_FIXTURE_SEED)))
    except ValueError:
        seed = DEFAULT_FIXTURE_SEED
    try:
        timeout = int(os.getenv("SOURCE_HTTP_TIMEOUT_SECONDS", "10"))
    except ValueError:
        timeout = 10
    return Settings(
        amap_api_key=os.getenv("AMAP_API_KEY", "").strip(),
        baidu_api_key=os.getenv("BAIDU_API_KEY", "").strip(),
        nbs_api_key=os.getenv("NBS_API_KEY", "").strip(),
        fixture_seed=seed,
        fixture_snapshot_date=os.getenv("FIXTURE_SNAPSHOT_DATE", FIXTURE_SNAPSHOT_DATE),
        fixture_dir=Path(os.getenv("FIXTURE_DIR", str(FIXTURE_DIR))),
        data_dir=DATA_DIR,
        ddl_dir=DDL_DIR,
        schema_dir=SCHEMA_DIR,
        database_url=_build_database_url(),
        postgis_schema=os.getenv("POSTGIS_SCHEMA", "public"),
        request_timeout_seconds=timeout,
    )
