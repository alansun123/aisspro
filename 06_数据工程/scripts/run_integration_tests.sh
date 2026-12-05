#!/usr/bin/env bash
# 数据工程集成测试一键执行脚本（PostGIS + Redis）。
#
# 背景：CI 的 Integration Test 阶段在 06_数据工程 下执行
#   `python -m pytest tests -v --tb=short -m integration`
# 该步骤必须真实执行集成用例。本脚本在开发机上复刻 CI 环境：
# 起一次性 PostGIS + Redis 容器，注入与 CI job 同名的环境变量，然后以
# 同样的命令跑 `-m integration`。
#
# 特性：
#   * 测试库独立于开发库（aisspro_data_test），不污染 DevOps 的 aisspro 库；
#   * Redis 使用独立端口（56379），不碰本机 6379 上的既有实例；
#   * 容器为一次性（--rm），脚本退出即清理；KEEP_DB=1 可保留以便排查；
#   * 幂等：DDL 重复执行不报错，脚本可反复运行；
#   * **禁止空跑**：pytest 选中数为 0（退出码 5）或存在失败/错误时脚本非零退出。
#
# 用法：
#   ./scripts/run_integration_tests.sh              # 起临时容器跑集成测试
#   KEEP_DB=1 ./scripts/run_integration_tests.sh    # 保留容器便于手工排查
#   ./scripts/run_integration_tests.sh --no-spawn   # 用已有环境变量，不起容器
#
# 注意：脚本内使用的是**本地开发用弱口令**，仅用于一次性测试容器，
#       与生产凭据无关；真实环境凭据一律走 .env / 环境变量，不入库。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PG_CONTAINER="aisspro-data-test-postgis"
REDIS_CONTAINER="aisspro-data-test-redis"
PG_IMAGE="postgis/postgis:15-3.4"
REDIS_IMAGE="redis:7.4-alpine"
PG_HOST_PORT="${PG_HOST_PORT:-55433}"
REDIS_HOST_PORT="${REDIS_HOST_PORT:-56379}"
WAIT_TIMEOUT="${WAIT_TIMEOUT:-90}"

SPAWN=1
for arg in "$@"; do
    case "${arg}" in
        --no-spawn) SPAWN=0 ;;
        *) echo "未知参数: ${arg}" >&2; exit 2 ;;
    esac
done

cleanup() {
    if [[ "${SPAWN}" -eq 1 && "${KEEP_DB:-0}" != "1" ]]; then
        docker rm -f "${PG_CONTAINER}" >/dev/null 2>&1 || true
        docker rm -f "${REDIS_CONTAINER}" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT

echo "[0/4] 依赖自检"
python3 - <<'PY'
import importlib.util
import sys

missing = [name for name in ("pytest", "psycopg2", "redis") if not importlib.util.find_spec(name)]
if missing:
    sys.stderr.write(
        "[错误] 缺少依赖: %s\n请先执行: python3 -m pip install -r requirements.txt\n" % ", ".join(missing)
    )
    sys.exit(1)
PY

if [[ "${SPAWN}" -eq 1 ]]; then
    if ! command -v docker >/dev/null 2>&1; then
        echo "[错误] 未找到 docker，无法启动测试容器" >&2
        exit 1
    fi

    echo "[1/4] 清理同名旧容器（若有）"
    docker rm -f "${PG_CONTAINER}" >/dev/null 2>&1 || true
    docker rm -f "${REDIS_CONTAINER}" >/dev/null 2>&1 || true

    echo "[2/4] 启动 PostGIS（${PG_IMAGE}，端口 ${PG_HOST_PORT}）与 Redis（${REDIS_IMAGE}，端口 ${REDIS_HOST_PORT}）"
    docker run -d --rm \
        --name "${PG_CONTAINER}" \
        -e POSTGRES_DB="aisspro_data_test" \
        -e POSTGRES_USER="aisspro" \
        -e POSTGRES_PASSWORD="dev_only_change_me" \
        -p "${PG_HOST_PORT}:5432" \
        "${PG_IMAGE}" >/dev/null
    docker run -d --rm \
        --name "${REDIS_CONTAINER}" \
        -p "${REDIS_HOST_PORT}:6379" \
        "${REDIS_IMAGE}" >/dev/null

    # 与 CI job env 同名，便于验证「CI 风格连接解析」这条路径
    export POSTGRES_HOST="localhost"
    export POSTGRES_PORT="${PG_HOST_PORT}"
    export POSTGRES_DB="aisspro_data_test"
    export POSTGRES_USER="aisspro"
    export POSTGRES_PASSWORD="dev_only_change_me"
    export REDIS_HOST="localhost"
    export REDIS_PORT="${REDIS_HOST_PORT}"

    echo "[3/4] 等待 PostGIS / Redis 就绪（最长 ${WAIT_TIMEOUT}s）"
    # 探针必须完成 **PostgreSQL 协议握手** 与 Redis PING，不能只探测 TCP 端口：
    # Docker 的端口代理在容器内服务尚未就绪时就会接受 TCP 连接，
    # 仅做 socket 探测会假阳性通过，随后 pytest 立即连接被拒。
    elapsed=0
    until python3 - <<'PY' >/dev/null 2>&1
import os
import sys

try:
    import psycopg2
    import redis

    psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
        connect_timeout=3,
    ).close()
    redis.Redis(
        host=os.environ["REDIS_HOST"],
        port=os.environ["REDIS_PORT"],
        socket_connect_timeout=3,
    ).ping()
except Exception:
    sys.exit(1)
PY
    do
        elapsed=$((elapsed + 1))
        if [[ "${elapsed}" -ge "${WAIT_TIMEOUT}" ]]; then
            echo "[错误] PostGIS / Redis 未在 ${WAIT_TIMEOUT}s 内就绪" >&2
            docker logs "${PG_CONTAINER}" 2>&1 | tail -20 >&2 || true
            docker logs "${REDIS_CONTAINER}" 2>&1 | tail -20 >&2 || true
            exit 1
        fi
        sleep 1
    done
else
    echo "[1/4] --no-spawn：沿用当前环境变量"
    if [[ -z "${POSTGIS_TEST_DSN:-}" && -z "${POSTGRES_HOST:-}" ]]; then
        echo "[错误] 未提供 POSTGIS_TEST_DSN 或 POSTGRES_HOST" >&2
        exit 1
    fi
    if [[ -z "${REDIS_TEST_URL:-}" && -z "${REDIS_URL:-}" && -z "${REDIS_HOST:-}" ]]; then
        echo "[错误] 未提供 REDIS_TEST_URL / REDIS_URL / REDIS_HOST" >&2
        exit 1
    fi
fi

echo "[4/4] 执行集成测试（与 CI 命令一致：-m integration）"
cd "${PROJECT_ROOT}"
set +e
python3 -m pytest tests -v --tb=short -m integration
status=$?
set -e

if [[ "${status}" -eq 5 ]]; then
    echo "[错误] -m integration 未选中任何用例（退出码 5）—— 禁止零用例空跑通过" >&2
    exit 1
fi
if [[ "${status}" -ne 0 ]]; then
    echo "[错误] 集成测试未全绿（pytest 退出码 ${status}）" >&2
    exit "${status}"
fi

echo "[完成] 集成测试全绿"
