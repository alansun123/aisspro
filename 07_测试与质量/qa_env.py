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
``AISS_DB_PORT``                  ``55432``                   本地 PostGIS 端口
``AISS_DB_NAME``                  ``aisspro_qa_test``         **隔离测试库**（不触碰开发库）
``AISS_DB_USER``                  ``postgres``                数据库用户
``AISS_DB_PASSWORD``              ``dev_only_change_me``      本机开发口令（非生产凭据）
``AISS_TEST_USER``                ``qa_tester``               主测试账号
``AISS_TEST_PASSWORD``            ``Qa@Test2026``             主测试账号口令
``AISS_TEST_USER_2``              ``qa_tester_b``             第二账号（越权 / 限流隔离）
``AISS_TEST_PASSWORD_2``          ``Qa@Test2026b``            第二账号口令
``AISS_JWT_SECRET``               本地测试专用密钥             HS256 签名密钥（≥32 字节）
``AISS_FLYWAY_IMAGE``             ``flyway/flyway:10-alpine`` 隔离库迁移镜像
``AISS_POSTGIS_CONTAINER``        ``aisspro-postgis``         本机 PostGIS 容器名
``AISS_RATE_LIMIT_MAX_REQUESTS``  ``200``                     限流用例的请求上限
``AISS_BACKEND_DEGRADED_AI_URL``  （空）                       指向故障 AI 的后端地址
``AISS_BACKEND_LOG_FILE``         （空）                       后端日志文件（审计断言）
===============================  ==========================  ==============================
"""

from __future__ import annotations

import os
from pathlib import Path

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
DB_HOST = os.environ.get("AISS_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("AISS_DB_PORT", "55432"))
DB_ADMIN_DB = os.environ.get("AISS_DB_ADMIN_DB", "postgres")
DB_NAME = os.environ.get("AISS_DB_NAME", "aisspro_qa_test")
DB_USER = os.environ.get("AISS_DB_USER", "postgres")
DB_PASSWORD = os.environ.get("AISS_DB_PASSWORD", "dev_only_change_me")

# ---------------------------------------------------------------------------
# 测试账号
# ---------------------------------------------------------------------------
TEST_USERNAME = os.environ.get("AISS_TEST_USER", "qa_tester")
TEST_PASSWORD = os.environ.get("AISS_TEST_PASSWORD", "Qa@Test2026")
SECOND_USERNAME = os.environ.get("AISS_TEST_USER_2", "qa_tester_b")
SECOND_PASSWORD = os.environ.get("AISS_TEST_PASSWORD_2", "Qa@Test2026b")
JWT_SECRET = os.environ.get(
    "AISS_JWT_SECRET", "aisspro-qa-local-only-test-secret-key-0123456789"
)

# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
FLYWAY_IMAGE = os.environ.get("AISS_FLYWAY_IMAGE", "flyway/flyway:10-alpine")
POSTGIS_CONTAINER = os.environ.get("AISS_POSTGIS_CONTAINER", "aisspro-postgis")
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
