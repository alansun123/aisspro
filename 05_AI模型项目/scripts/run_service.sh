#!/usr/bin/env bash
# ======================================================================================
# 启动 AISSPRO AI 评分服务
#
# 用法：
#   bash scripts/run_service.sh                 # 默认 0.0.0.0:8000
#   AI_SERVICE_PORT=8010 bash scripts/run_service.sh
#
# 说明：
#   脚本通过 PYTHONPATH=src 定位包，**不依赖 pip install**。
#   原因：macOS 会给「隐藏目录（.venv/）内新建的文件」打上 hidden 标志位，
#   而 Python 3.13 的 site.py 会**静默跳过**带 hidden 标志的 .pth 文件，
#   导致 `pip install -e .` 生成的路径钩子在 macOS + Python 3.13 下不生效。
# ======================================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "${PYTHON_BIN}" ]]; then
  if [[ -x ".venv/bin/python" ]]; then
    PYTHON_BIN=".venv/bin/python"
  else
    PYTHON_BIN="python3"
  fi
fi

export PYTHONPATH="${PROJECT_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}"
export AI_SERVICE_HOST="${AI_SERVICE_HOST:-0.0.0.0}"
export AI_SERVICE_PORT="${AI_SERVICE_PORT:-8000}"

echo "启动 AISSPRO AI 评分服务 → ${AI_SERVICE_HOST}:${AI_SERVICE_PORT}"
echo "解释器: ${PYTHON_BIN}   PYTHONPATH: ${PYTHONPATH}"
exec "${PYTHON_BIN}" -m aisspro_ai
