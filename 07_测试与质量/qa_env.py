"""AISSPRO A5 · 测试环境配置（单一来源）。

集中定义服务地址、数据库连接与测试账号等环境变量，
供根 ``conftest.py`` 与 ``security/conftest.py`` 共用，避免 conftest 之间互相 import 造成循环依赖。

所有配置项均可用环境变量覆盖，默认值对应本机开发环境：

===============================  ==========================  ==============================
变量                              默认值                       说明
===============================  ==========================  ==============================
``AISS_BASE_URL``                 ``http://localhost:8080``   后端服务地址
``AISS_AI_URL``                   ``http://localhost:8000``   AI 评分服务地址
``AISS_WEB_URL``                  ``http://localhost:5173``   前端 dev server（Cypress）
``AISS_DB_HOST``                  ``127.0.0.1``               本地 PostGIS 主机
``AISS_DB_PORT``                  *自动发现*                  本地 PostGIS 宿主端口
``AISS_DB_NAME``                  ``aisspro_qa_test``         **隔离测试库**（不触碰开发库）
``AISS_DB_USER``                  *自动发现*                  数据库用户（Docker 探测 → ``.env`` → ``postgres``）
``AISS_DB_PASSWORD``              *自动发现*                  数据库口令（**无内置兜底**，见下方说明）
``AISS_TEST_USER``                ``qa_tester``               主测试账号
``AISS_TEST_PASSWORD``            （空，必填）                主测试账号口令 —— **只从环境变量读，仓库内不存明文**
``AISS_TEST_USER_2``              ``qa_tester_b``             第二账号（越权 / 限流隔离）
``AISS_TEST_PASSWORD_2``          （空，必填）                第二账号口令 —— 同上
``AISS_TEST_ADMIN_USER``          ``qa_admin``                ADMIN 角色测试账号（D-003 角色鉴权）
``AISS_TEST_ADMIN_PASSWORD``      （空，必填）                ADMIN 账号口令 —— 同上
``AISS_JWT_SECRET``               本地测试专用密钥             HS256 签名密钥（≥32 字节）
``AISS_FLYWAY_IMAGE``             ``flyway/flyway:10-alpine`` 隔离库迁移镜像
``AISS_POSTGIS_CONTAINER``        *自动发现*                  本机 PostGIS 容器名
``AISS_RATE_LIMIT_MAX_REQUESTS``  ``200``                     限流用例的请求上限
``AISS_BACKEND_DEGRADED_AI_URL``  （空）                       指向故障 AI 的后端地址
``AISS_BACKEND_LOG_FILE``         （空）                       后端日志文件（审计断言）
===============================  ==========================  ==============================

> **数据库参数自动发现**：PostGIS 容器由 @DataEngineer 维护，容器名与宿主端口会随重建而变化
> （实测出现过 ``aisspro-postgis`` @ 55432 → ``aisspro-postgis-1`` @ 5432
> → 临时 ``aisspro-data-test-postgis`` @ 55433）。因此端口、账号、口令与容器名
> **默认从 Docker 自动探测**，探测失败才回退。
> 显式设置环境变量始终优先于自动发现。

> **口令无内置兜底（D-010 整改后）**：2026-12-06 @DevOps 将 compose 中的弱口令默认值改为
> **空占位**，真值只存于 ``08_基础设施/docker/.env``；同时 ``POSTGRES_PASSWORD`` 已轮换且**不回滚**。
> 因此 ``DB_PASSWORD`` 的优先级为 **显式环境变量 > Docker 自动发现 > ``.env`` 文件 > 空串**，
> **不再内置任何口令兜底值** —— 空串会让连接显式失败，
> 优于用一个已失效的旧口令把问题掩盖成「环境未就绪」。
>
> **测试账号口令同理**：``TEST_PASSWORD`` / ``SECOND_PASSWORD`` / ``ADMIN_PASSWORD``
> 一律**只从环境变量读**（仓库内不留明文，见 D-010）；未提供时为空串，
> 相关用例按「环境未就绪」跳过（skip），不记成产品缺陷。
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict

#: 测试质量目录
QA_DIR = Path(__file__).resolve().parent
#: 仓库根目录
REPO_ROOT = QA_DIR.parent

# ---------------------------------------------------------------------------
# 服务地址
# ---------------------------------------------------------------------------
BACKEND_URL = os.environ.get("AISS_BASE_URL", "http://localhost:8080").rstrip("/")
AI_URL = os.environ.get("AISS_AI_URL", "http://localhost:8000").rstrip("/")
WEB_URL = os.environ.get("AISS_WEB_URL", "http://localhost:5173").rstrip("/")

# ---------------------------------------------------------------------------
# 数据库（隔离测试库）
# ---------------------------------------------------------------------------
def _discover_postgis() -> Dict[str, Any]:
    """自动发现本机 PostGIS 容器的名称、宿主端口与凭据。

    **为什么需要自动发现**：PostGIS 容器由 @DataEngineer 维护，容器名与宿主端口
    会随重建而变化（实测出现过 `aisspro-postgis` @ 55432 → `aisspro-postgis-1` @ 5432
    → 临时 `aisspro-data-test-postgis` @ 55433）。把端口写死会导致隔离库用例整片
    error —— 那是**环境漂移**而不是产品缺陷，必须自动适配而不是反复改硬编码值。

    优先级：显式环境变量 > Docker 自动发现 > 内置兜底值。

    Returns:
        含 ``container`` / ``port`` / ``user`` / ``password`` / ``db`` 的字典；
        Docker 不可用时全部返回 ``None``。
    """
    fallback: Dict[str, Any] = {"container": None, "port": None, "user": None,
                               "password": None, "db": None}
    if shutil.which("docker") is None:
        return fallback
    try:
        listing = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}\t{{.Ports}}"],
            capture_output=True, text=True, timeout=20,
        )
    except Exception:  # noqa: BLE001 - 探测失败一律回退到内置默认值
        return fallback
    if listing.returncode != 0:
        return fallback

    candidates = []
    for line in listing.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        name, ports = parts[0].strip(), parts[1]
        if "postgis" not in name.lower():
            continue
        # 形如 "0.0.0.0:5432->5432/tcp"
        for chunk in ports.split(","):
            if "->5432/tcp" not in chunk:
                continue
            host_part = chunk.split("->")[0]
            if ":" not in host_part:
                continue
            try:
                port = int(host_part.rsplit(":", 1)[1])
            except ValueError:
                continue
            candidates.append((name, port))
    if not candidates:
        return fallback

    # 确定性排序：精确匹配优先，其次按名称
    candidates.sort(key=lambda item: (0 if item[0] == "aisspro-postgis" else 1, item[0]))
    container, port = candidates[0]

    user = password = db = None
    try:
        env_out = subprocess.run(
            ["docker", "inspect", container, "--format",
             "{{range .Config.Env}}{{println .}}{{end}}"],
            capture_output=True, text=True, timeout=20,
        )
        for line in env_out.stdout.splitlines():
            if line.startswith("POSTGRES_USER="):
                user = line.split("=", 1)[1].strip()
            elif line.startswith("POSTGRES_PASSWORD="):
                password = line.split("=", 1)[1].strip()
            elif line.startswith("POSTGRES_DB="):
                db = line.split("=", 1)[1].strip()
    except Exception:  # noqa: BLE001 - 取不到凭据时用兜底
        pass

    return {"container": container, "port": port, "user": user, "password": password, "db": db}


_POSTGIS = _discover_postgis()


def _read_dotenv_value(key: str) -> str | None:
    """从仓库 ``08_基础设施/docker/.env`` 读取配置值。

    **为什么需要**：2026-12-06 @DevOps 完成 D-010 整改 —— compose 中的弱口令/密钥默认值
    已改为**空占位**，真值只存在于 ``.env``；同时 ``POSTGRES_PASSWORD`` 已轮换且**不回滚**。
    因此 QA 侧**禁止再内置任何口令兜底值**（旧值已失效，且内置弱口令本身就是安全隐患）。

    优先级：显式环境变量 > Docker 自动发现 > ``.env`` 文件 > 空串（让连接显式失败，
    而不是用一个已失效的旧口令把问题掩盖成「环境未就绪」）。

    Args:
        key: ``.env`` 中的键名。

    Returns:
        取到的值（已剥离首尾引号）；文件不存在、键缺失或读取异常时返回 ``None``。
    """
    env_file = REPO_ROOT / "08_基础设施" / "docker" / ".env"
    if not env_file.exists():
        return None
    try:
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            if name.strip() != key:
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            return value
    except Exception:  # noqa: BLE001 - 读取失败一律回退，不掩盖为「有值」
        return None
    return None


DB_HOST = os.environ.get("AISS_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("AISS_DB_PORT", _POSTGIS["port"] or 55432))
DB_ADMIN_DB = os.environ.get("AISS_DB_ADMIN_DB", "postgres")
DB_NAME = os.environ.get("AISS_DB_NAME", "aisspro_qa_test")
DB_USER = os.environ.get(
    "AISS_DB_USER", _POSTGIS["user"] or _read_dotenv_value("POSTGRES_USER") or "postgres"
)
#: 数据库口令 —— **不得内置兜底值**（D-010：旧弱口令已轮换且不回滚）
DB_PASSWORD = os.environ.get(
    "AISS_DB_PASSWORD",
    _POSTGIS["password"] or _read_dotenv_value("POSTGRES_PASSWORD") or "",
)

# ---------------------------------------------------------------------------
# 测试账号
# ---------------------------------------------------------------------------
TEST_USERNAME = os.environ.get("AISS_TEST_USER", "qa_tester")
#: 测试口令 —— **只从环境变量读，仓库内不存明文**（D-010）；未提供为空串 → 相关用例 skip
TEST_PASSWORD = os.environ.get("AISS_TEST_PASSWORD", "")
SECOND_USERNAME = os.environ.get("AISS_TEST_USER_2", "qa_tester_b")
SECOND_PASSWORD = os.environ.get("AISS_TEST_PASSWORD_2", "")
#: ADMIN 角色测试账号 —— D-003 裁决方案 B（JWT 角色声明 + @PreAuthorize）落地后，
#: ``DELETE /api/v1/locations/{id}`` 仅 ADMIN 可用，角色型 3002 断言需要该账号。
#: 后端启动时须在 ``AUTH_USERS`` 中为该账号标注 ``:ADMIN``，否则相关用例跳过。
ADMIN_USERNAME = os.environ.get("AISS_TEST_ADMIN_USER", "qa_admin")
#: ADMIN 账号口令 —— **只从环境变量读**（D-010）；未提供为空串 → 相关用例 skip
ADMIN_PASSWORD = os.environ.get("AISS_TEST_ADMIN_PASSWORD", "")
JWT_SECRET = os.environ.get(
    "AISS_JWT_SECRET", "aisspro-qa-local-only-test-secret-key-0123456789"
)

# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
FLYWAY_IMAGE = os.environ.get("AISS_FLYWAY_IMAGE", "flyway/flyway:10-alpine")
#: PostGIS 容器名 —— 默认由 Docker 自动发现（容器名/端口会随 @DataEngineer 重建而变）
POSTGIS_CONTAINER = os.environ.get(
    "AISS_POSTGIS_CONTAINER", _POSTGIS["container"] or "aisspro-postgis"
)
RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("AISS_RATE_LIMIT_MAX_REQUESTS", "200"))
DEGRADED_BACKEND_URL = os.environ.get("AISS_BACKEND_DEGRADED_AI_URL", "").rstrip("/")
BACKEND_LOG_FILE = os.environ.get("AISS_BACKEND_LOG_FILE", "")

# ---------------------------------------------------------------------------
# 仓库内路径（只读引用）
# ---------------------------------------------------------------------------
#: A2 Backend 的 Flyway 迁移目录（数据库唯一建表路径）
MIGRATIONS_DIR = REPO_ROOT / "04_后端项目" / "src" / "main" / "resources" / "db" / "migration"
#: A4 DataEngineer 的数据层 DDL 目录
DATA_DDL_DIR = REPO_ROOT / "06_数据工程" / "db" / "ddl"
#: A4 的 schema JSON 目录
SCHEMA_DIR = REPO_ROOT / "06_数据工程" / "schemas"
#: A4 的 Python 工程根（``src.coords`` / ``src.contracts`` 以包形式导入）
DATA_PROJECT_DIR = REPO_ROOT / "06_数据工程"
#: A3 的 AI 评分服务源码
AI_SRC_DIR = REPO_ROOT / "05_AI模型项目" / "src"
#: A3 的 AI 评分服务工程根
AI_PROJECT_DIR = REPO_ROOT / "05_AI模型项目"
#: A2 Backend 的源码根
BACKEND_SRC_DIR = REPO_ROOT / "04_后端项目" / "src" / "main" / "java"
