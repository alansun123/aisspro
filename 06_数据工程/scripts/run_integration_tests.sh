#!/usr/bin/env bash
# PostGIS 集成测试一键执行脚本。
#
# 背景：本迭代验收要求测试用例覆盖率 100%，而 PostGIS 集成测试在无数据库环境
# 下会整组 skip。本脚本起一个隔离的 PostGIS 容器并建专用测试库，跑完后清理，
# 使 12 条集成测试在开发机上也能真实执行（而非跳过）。
#
# 特性：
#   * 测试库独立于开发库（默认 aisspro_data_test），不污染 DevOps 的 aisspro 库；
#   * 容器为一次性（--rm），脚本退出即清理；
#   * 已存在同名容器时先清理，避免端口与名称冲突；
#   * 幂等：DDL 重复执行不报错，脚本可反复运行。
#
# 用法：
#   ./scripts/run_integration_tests.sh              # 起临时容器跑全部测试
#   KEEP_DB=1 ./scripts/run_integration_tests.sh    # 保留容器便于手工排查
#   ./scripts/run_integration_tests.sh --no-spawn   # 用已有 POSTGIS_TEST_DSN，不起容器
#
# 注意：脚本内使用的是**本地开发用弱口令**，仅用于一次性测试容器，
#       与生产凭据无关；真实环境凭据一律走 .env / 环境变量，不入库。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CONTAINER_NAME="aisspro-data-test-postgis"
PG_IMAGE="postgis/postgis:15-3.4"
PG_HOST_PORT="${PG_HOST_PORT:-55433}"
PG_DB="aisspro_data_test"
PG_USER="aisspro"
PG_PASSWORD="dev_only_change_me"
WAIT_TIMEOUT="${WAIT_TIMEOUT:-60}"

SPAWN=1
for arg in "$@"; do
    case "${arg}" in
        --no-spawn) SPAWN=0 ;;
        *) echo "未知参数: ${arg}" >&2; exit 2 ;;
    esac
done

cleanup() {
    if [[ "${SPAWN}" -eq 1 && "${KEEP_DB:-0}" != "1" ]]; then
        docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT

if [[ "${SPAWN}" -eq 1 ]]; then
    if ! command -v docker >/dev/null 2>&1; then
        echo "[错误] 未找到 docker，无法启动 PostGIS 测试容器" >&2
        exit 1
    fi

    echo "[1/4] 清理同名旧容器（若有）"
    docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true

    echo "[2/4] 启动 PostGIS 容器 ${PG_IMAGE}（端口 ${PG_HOST_PORT}）"
    docker run -d --rm \
        --name "${CONTAINER_NAME}" \
        -e POSTGRES_DB="${PG_DB}" \
        -e POSTGRES_USER="${PG_USER}" \
        -e POSTGRES_PASSWORD="${PG_PASSWORD}" \
        -p "${PG_HOST_PORT}:5432" \
        "${PG_IMAGE}" >/dev/null

    echo "[3/4] 等待数据库就绪（最长 ${WAIT_TIMEOUT}s）"
    # 探针必须完成 **PostgreSQL 协议握手**，不能只探测 TCP 端口：
    # Docker 的端口代理在容器内 postgres 尚未就绪时就会接受 TCP 连接，
    # 仅做 socket 探测会假阳性通过，随后 pytest 立即连接被拒。
    elapsed=0
    until python3 -c "
import psycopg2, sys
try:
    conn = psycopg2.connect(
        host='127.0.0.1', port=${PG_HOST_PORT}, user='${PG_USER}',
        password='${PG_PASSWORD}', dbname='${PG_DB}', connect_timeout=3,
    )
    conn.close()
except Exception:
    sys.exit(1)
" >/dev/null 2>&1; do
        elapsed=$((elapsed + 1))
        if [[ "${elapsed}" -ge "${WAIT_TIMEOUT}" ]]; then
            echo "[错误] PostGIS 未在 ${WAIT_TIMEOUT}s 内就绪" >&2
            docker logs "${CONTAINER_NAME}" 2>&1 | tail -20 >&2 || true
            exit 1
        fi
        sleep 1
    done

    export POSTGIS_TEST_DSN="postgresql://${PG_USER}:${PG_PASSWORD}@localhost:${PG_HOST_PORT}/${PG_DB}"
fi

if [[ -z "${POSTGIS_TEST_DSN:-}" ]]; then
    echo "[错误] 未提供 POSTGIS_TEST_DSN，且 --no-spawn 未指定有效 DSN" >&2
    exit 1
fi

echo "[4/4] 执行测试（DSN 已就绪）"
cd "${PROJECT_ROOT}"
POSTGIS_TEST_DSN="${POSTGIS_TEST_DSN}" python3 -m pytest tests/ -q
