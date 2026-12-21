"""AISSPRO A5 测试质量Agent · pytest 全局夹具。

契约来源：
* ``00_项目管理/03_协同看板.md``「契约冻结」——接口 1/2/3、统一响应体、错误码分段；
* ``00_项目管理/02_开发规范.md`` 第六章——测试分级、用例命名、测试数据规范；
* ``00_项目管理/03_协同看板.md``「表结构归属与建表路径」——数据库仅一条建表路径（Flyway）。

设计要点
--------
1. **不伪造通过**：依赖服务未就绪时，相关用例标记 ``skip``，跳过原因写明「待环境就绪后执行」。
2. **隔离测试库**：数据库用例一律落在独立库（基础名 ``aisspro_qa_test``，**每个会话派生唯一后缀**），
   不触碰开发库 ``aisspro``；
   隔离库通过 **Flyway** 迁移建立（与生产同一建表路径），而非手工执行 DDL。
3. **工厂方法**：测试数据由 ``factories/`` 生成，用例内禁止硬编码请求体。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

import pytest

from qa_env import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    AI_PROJECT_DIR,
    AI_SRC_DIR,
    AI_URL,
    BACKEND_LOG_FILE,
    BACKEND_URL,
    DATA_DDL_DIR,
    DATA_PROJECT_DIR,
    DB_ADMIN_DB,
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    DEGRADED_BACKEND_URL,
    FLYWAY_IMAGE,
    JWT_SECRET,
    MIGRATIONS_DIR,
    POSTGIS_CONTAINER,
    QA_DIR,
    RATE_LIMIT_MAX_REQUESTS,
    REPO_ROOT,
    SCHEMA_DIR,
    SECOND_PASSWORD,
    SECOND_USERNAME,
    TEST_PASSWORD,
    TEST_USERNAME,
    WEB_URL,
)

# ---------------------------------------------------------------------------
# 路径常量与环境变量统一由 qa_env 提供（单一来源，避免 conftest 互相 import）
# ---------------------------------------------------------------------------
if str(QA_DIR) not in sys.path:
    sys.path.insert(0, str(QA_DIR))
if str(DATA_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_PROJECT_DIR))


# ---------------------------------------------------------------------------
# 服务探活
# ---------------------------------------------------------------------------
def _probe(url: str, path: str = "/actuator/health", timeout: float = 3.0) -> bool:
    """探测服务是否可达。

    Args:
        url: 服务根地址。
        path: 健康检查路径。
        timeout: 超时秒数。

    Returns:
        服务可达返回 True。
    """
    import httpx

    try:
        response = httpx.get(f"{url}{path}", timeout=timeout)
        return response.status_code < 500
    except Exception:  # noqa: BLE001 - 探活失败一律视为不可用
        return False


@pytest.fixture(scope="session")
def backend_url() -> str:
    """后端服务根地址。"""
    return BACKEND_URL


@pytest.fixture(scope="session")
def ai_url() -> str:
    """AI 评分服务根地址。"""
    return AI_URL


@pytest.fixture(scope="session")
def web_url() -> str:
    """前端 dev server 地址（Cypress 用）。"""
    return WEB_URL


@pytest.fixture(scope="session")
def backend_live() -> bool:
    """后端是否在线。离线时相关用例 skip（不伪造通过）。"""
    return _probe(BACKEND_URL)


@pytest.fixture(scope="session")
def ai_live() -> bool:
    """AI 评分服务是否在线。"""
    return _probe(AI_URL, "/health")


@pytest.fixture()
def require_backend(backend_live: bool) -> None:
    """要求后端在线，否则跳过并说明「待环境就绪后执行」。"""
    if not backend_live:
        pytest.skip(f"待环境就绪后执行：后端未启动（{BACKEND_URL}）")


@pytest.fixture()
def require_ai(ai_live: bool) -> None:
    """要求 AI 评分服务在线，否则跳过。"""
    if not ai_live:
        pytest.skip(f"待环境就绪后执行：AI 评分服务未启动（{AI_URL}）")


# ---------------------------------------------------------------------------
# HTTP 客户端
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def backend_client(backend_live: bool):
    """后端 HTTP 客户端（会话级复用连接）。

    后端不可用时直接跳过 —— 保证「不伪造通过」，也不向死地址发起请求。
    """
    import httpx

    if not backend_live:
        pytest.skip(f"待环境就绪后执行：后端未启动（{BACKEND_URL}）")
    with httpx.Client(base_url=BACKEND_URL, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
def ai_client(ai_live: bool):
    """AI 评分服务 HTTP 客户端（服务不可用时跳过）。"""
    import httpx

    if not ai_live:
        pytest.skip(f"待环境就绪后执行：AI 评分服务未启动（{AI_URL}）")
    with httpx.Client(base_url=AI_URL, timeout=30.0) as client:
        yield client


# ---------------------------------------------------------------------------
# 鉴权
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def auth_token(backend_live: bool, backend_client) -> str:
    """登录后取得的 JWT。

    后端不可用或测试账号未配置时跳过（标注「待环境就绪后执行」）。
    """
    response = backend_client.post(
        "/api/v1/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    if response.status_code != 200:
        pytest.skip(
            f"待环境就绪后执行：登录未成功（HTTP {response.status_code}），"
            f"请配置后端 AUTH_USERS（账号 {TEST_USERNAME}）"
        )
    body = response.json()
    token = (body.get("data") or {}).get("token")
    if not token:
        pytest.skip("待环境就绪后执行：登录响应未包含 token")
    return token


@pytest.fixture()
def auth_headers(auth_token: str) -> Dict[str, str]:
    """带 JWT 的请求头。"""
    return {"Authorization": f"Bearer {auth_token}"}


# ---------------------------------------------------------------------------
# 角色化账号（D-003 裁决方案 B：JWT roles 声明 + @PreAuthorize）
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def account_login(backend_client) -> Dict[str, Any]:
    """主测试账号的登录结果（含 token 与角色声明）。

    产出:
        ``{"token": str, "roles": list[str]}``。
    """
    from factories.auth_factory import login_with_roles

    result = login_with_roles(backend_client, TEST_USERNAME, TEST_PASSWORD)
    if not result["ok"]:
        pytest.skip(
            f"待环境就绪后执行：登录未成功（HTTP {result['status_code']}），"
            f"请配置后端 AUTH_USERS（账号 {TEST_USERNAME}）"
        )
    return result


@pytest.fixture(scope="session")
def admin_account(backend_client) -> Dict[str, Any]:
    """ADMIN 角色账号的登录结果。

    后端未为 ``AISS_TEST_ADMIN_USER`` 授予 ADMIN 角色时跳过（写明原因，不伪造通过）。
    """
    from factories.auth_factory import login_with_roles

    result = login_with_roles(backend_client, ADMIN_USERNAME, ADMIN_PASSWORD)
    if not result["ok"]:
        pytest.skip(
            f"待环境就绪后执行：ADMIN 测试账号不可用（HTTP {result['status_code']}），"
            f"请在后端 AUTH_USERS 中配置 {ADMIN_USERNAME}:<bcrypt>:ADMIN"
        )
    if "ADMIN" not in result["roles"]:
        pytest.skip(
            f"待环境就绪后执行：账号 {ADMIN_USERNAME} 未被授予 ADMIN 角色"
            f"（实际 roles={result['roles']}）"
        )
    return result


@pytest.fixture(scope="session")
def user_account(backend_client) -> Dict[str, Any]:
    """USER 角色账号的登录结果（角色型 3002 断言的前提）。

    依次尝试主测试账号与第二测试账号；两者都不是 USER 角色时跳过。
    """
    from factories.auth_factory import login_with_roles

    for username, password in (
        (TEST_USERNAME, TEST_PASSWORD),
        (SECOND_USERNAME, SECOND_PASSWORD),
    ):
        result = login_with_roles(backend_client, username, password)
        if result["ok"] and "USER" in result["roles"]:
            return result
    pytest.skip(
        "待环境就绪后执行：后端未下发 roles 声明，或测试账号均未配置 USER 角色"
        "（D-003 方案 B 需在 AUTH_USERS 中为账号标注 :USER）"
    )



# ---------------------------------------------------------------------------
# 隔离测试库（Flyway 唯一建表路径）
# ---------------------------------------------------------------------------
def _run_sql_admin(statements: list[str]) -> None:
    """在管理库上执行 SQL 语句（自动提交）。"""
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD, dbname=DB_ADMIN_DB
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with conn.cursor() as cur:
            for statement in statements:
                cur.execute(statement)
    finally:
        conn.close()


def _session_db_name() -> str:
    """本会话使用的隔离库名（**会话唯一**）。

    为什么必须唯一（2026-12-13 实测踩坑）：隔离库由会话级夹具在**开始时创建、结束时销毁**。
    若两名 Agent 的 pytest 会话**同时**跑，共用同名库时，一方的会话收尾会把另一方正在用的库
    ``DROP`` 掉，另一方随后建连接就会报
    ``psycopg2.OperationalError: FATAL: database "aisspro_qa_test" does not exist``（setup 阶段 error）。
    派生进程号后缀后，两个会话各建各的库，互不影响。

    显式设置 ``AISS_DB_NAME`` 时**按指定名使用**（不派生后缀），便于人工复现。

    Returns:
        隔离库名。
    """
    if os.environ.get("AISS_DB_NAME", "").strip():
        return DB_NAME
    return f"{DB_NAME}_{os.getpid()}"


def _database_exists(name: str) -> bool:
    """在管理库上检查目标库是否存在。

    Args:
        name: 数据库名。

    Returns:
        存在返回 ``True``。
    """
    import psycopg2

    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD, dbname=DB_ADMIN_DB
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
            return cur.fetchone() is not None
    finally:
        conn.close()


def _ensure_database(name: str) -> bool:
    """确保隔离库存在，不存在则创建（已存在不报错）。

    **建库 → Flyway 迁移 → 连接**是本目录数据库用例的唯一路径；
    「确保存在」这一步保证「全量跑」与「单独跑」行为一致 —— 不再依赖
    「上一个会话已经建好库」这种隐含前提。

    Args:
        name: 数据库名。

    Returns:
        本次调用是否新建了库。
    """
    import psycopg2

    if _database_exists(name):
        return False
    try:
        _run_sql_admin([f'CREATE DATABASE "{name}"'])
    except psycopg2.errors.DuplicateDatabase:  # pragma: no cover - 并发下可能已被对方建好
        return False
    return True


def _flyway_migrate(database: str) -> subprocess.CompletedProcess:
    """用 Flyway 对指定库执行迁移。

    复用本机 PostGIS 容器的网络命名空间，因此连接串固定为 ``localhost:5432``。

    Args:
        database: 目标数据库名。

    Returns:
        Flyway 进程结果。
    """
    command = [
        "docker", "run", "--rm",
        "--network", f"container:{POSTGIS_CONTAINER}",
        "-v", f"{MIGRATIONS_DIR}:/flyway/sql",
        "-e", f"FLYWAY_URL=jdbc:postgresql://localhost:5432/{database}",
        "-e", f"FLYWAY_USER={DB_USER}",
        "-e", f"FLYWAY_PASSWORD={DB_PASSWORD}",
        "-e", "FLYWAY_LOCATIONS=filesystem:/flyway/sql",
        FLYWAY_IMAGE, "migrate",
    ]
    return subprocess.run(command, capture_output=True, text=True, timeout=300)


def _flyway_validate(database: str) -> subprocess.CompletedProcess:
    """校验 Flyway 迁移脚本与数据库状态一致。"""
    command = [
        "docker", "run", "--rm",
        "--network", f"container:{POSTGIS_CONTAINER}",
        "-v", f"{MIGRATIONS_DIR}:/flyway/sql",
        "-e", f"FLYWAY_URL=jdbc:postgresql://localhost:5432/{database}",
        "-e", f"FLYWAY_USER={DB_USER}",
        "-e", f"FLYWAY_PASSWORD={DB_PASSWORD}",
        "-e", "FLYWAY_LOCATIONS=filesystem:/flyway/sql",
        FLYWAY_IMAGE, "validate",
    ]
    return subprocess.run(command, capture_output=True, text=True, timeout=300)


@pytest.fixture(scope="session")
def docker_available() -> bool:
    """本机 Docker 是否可用（隔离库与 Flyway 依赖）。"""
    if shutil.which("docker") is None:
        return False
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=30,
        )
        return result.returncode == 0
    except Exception:  # noqa: BLE001
        return False


@pytest.fixture(scope="session")
def qa_database(docker_available: bool) -> Iterator[Dict[str, Any]]:
    """隔离测试库：**建库 → Flyway 迁移 → 连接**，会话结束后销毁。

    产出:
        含 ``dsn`` / ``name`` 等连接参数的字典。
    """
    if not docker_available:
        pytest.skip("待环境就绪后执行：本机 Docker 不可用，无法建立隔离测试库")
    if not MIGRATIONS_DIR.exists():
        pytest.skip(f"待环境就绪后执行：Flyway 迁移目录不存在（{MIGRATIONS_DIR}）")

    db_name = _session_db_name()

    # 重建隔离库：先删（本会话可能复用了同名残留），再确保存在
    try:
        _run_sql_admin([f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'])
    except Exception:  # noqa: BLE001 - 删不掉就按「可能已存在」继续，由 _ensure_database 兜底
        pass
    try:
        _ensure_database(db_name)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"待环境就绪后执行：无法创建隔离测试库 {db_name}（{exc}）")

    # 用 Flyway 建表 —— 数据库中任何一张表只经这一条路径创建
    result = _flyway_migrate(db_name)
    if result.returncode != 0:
        # 并发场景：库可能刚被其它会话删掉 —— 重建后重试一次
        _ensure_database(db_name)
        result = _flyway_migrate(db_name)
    if result.returncode != 0:
        pytest.skip(f"待环境就绪后执行：Flyway 迁移失败\n{result.stdout}\n{result.stderr}")

    yield {
        "name": db_name,
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "dsn": f"host={DB_HOST} port={DB_PORT} user={DB_USER} password={DB_PASSWORD} dbname={db_name}",
    }

    # 清理：销毁本会话的隔离库，不留残留（只删自己那一个，不影响并发会话）
    try:
        _run_sql_admin([f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'])
    except Exception:  # noqa: BLE001 - 清理失败不掩盖用例结果
        pass


def _connect_isolation_db(qa_database: Dict[str, Any]) -> Any:
    """连接隔离库；库不存在时**自愈**（重建 → Flyway 迁移 → 重连）。

    2026-12-13 实测踩坑：隔离库被其它并发会话销毁后，本会话的用例会在 setup 阶段报
    ``FATAL: database "..." does not exist``。此处做有界重试自愈，
    保证「全量跑」与「单独跑」一致（**不**用 skip / xfail 掩盖）。

    Args:
        qa_database: 隔离库连接参数。

    Returns:
        psycopg2 连接对象。
    """
    import psycopg2

    last_error: Optional[Exception] = None
    for attempt in range(3):
        try:
            return psycopg2.connect(qa_database["dsn"])
        except psycopg2.OperationalError as exc:
            last_error = exc
            if "does not exist" not in str(exc) or attempt == 2:
                raise
            # 库被并发会话销毁 → 重建 + 重新迁移后重试
            _ensure_database(qa_database["name"])
            migrate = _flyway_migrate(qa_database["name"])
            if migrate.returncode != 0:
                raise
            time.sleep(1)
    raise last_error  # pragma: no cover - 循环内必然 raise 或 return


@pytest.fixture()
def db_conn(qa_database: Dict[str, Any]) -> Iterator[Any]:
    """隔离测试库连接（用例级）。"""
    conn = _connect_isolation_db(qa_database)
    try:
        yield conn
        conn.rollback()
    finally:
        conn.close()


@pytest.fixture(scope="session")
def flyway_migrator(qa_database: Dict[str, Any]):
    """暴露 Flyway 调用能力，供幂等性用例复用。"""
    return {
        "migrate": lambda: _flyway_migrate(qa_database["name"]),
        "validate": lambda: _flyway_validate(qa_database["name"]),
    }


# ---------------------------------------------------------------------------
# 其它
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def repo_root() -> Path:
    """仓库根目录。"""
    return REPO_ROOT


@pytest.fixture(scope="session")
def migrations_dir() -> Path:
    """Flyway 迁移目录。"""
    return MIGRATIONS_DIR


@pytest.fixture(scope="session")
def data_ddl_dir() -> Path:
    """A4 数据层 DDL 目录。"""
    return DATA_DDL_DIR


@pytest.fixture(scope="session")
def schema_dir() -> Path:
    """A4 schema JSON 目录。"""
    return SCHEMA_DIR


def wait_for_service(url: str, path: str, timeout: float = 60.0, interval: float = 1.0) -> bool:
    """轮询等待服务就绪。

    Args:
        url: 服务根地址。
        path: 健康检查路径。
        timeout: 最长等待秒数。
        interval: 轮询间隔秒数。

    Returns:
        就绪返回 True，超时返回 False。
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _probe(url, path):
            return True
        time.sleep(interval)
    return False
