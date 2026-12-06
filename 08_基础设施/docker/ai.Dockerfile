# =============================================================================
# AISSPRO AI 评分服务镜像（切片 V6）
#
# 构建上下文 = **仓库根**（本 Dockerfile 只读引用，不修改他人目录）：
#   docker build -f 08_基础设施/docker/ai.Dockerfile -t aisspro/ai:0.1.0 .
#
# 设计要点：
#   - 基础镜像 python:3.12-slim；xgboost / lightgbm 需要 OpenMP 运行时（libgomp1）
#   - **模型在构建期生成**：模型二进制（*.joblib）与 models/artifacts/ 已被 .gitignore
#     排除，不在 Git 里。若不构建期训练，/health 会返回 degraded 且 /api/v1/ai/score
#     返回 503。故此处在 COPY 源码后执行 `python models/train.py`。
#   - 上下文为仓库根，配合 08_基础设施/docker/ai.Dockerfile.dockerignore
#     排除 .venv / __pycache__ / 陈旧的 models/artifacts 与保密材料
#   - 非 root 运行：uid 10002 的 aisspro 用户
#   - 无密钥：镜像内不含任何口令/Token/Secret
#   - 含 healthcheck：探测 /health（A3 约定 liveness 用 HTTP 200，
#     readiness 由 K8s readinessProbe 另行判断 status == "healthy"）
#   - 启动走 scripts/run_service.sh（PYTHONPATH=src 定位包，不依赖 pip install）
# =============================================================================

FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="AISSPRO AI Service" \
      org.opencontainers.image.description="AISSPRO AI智能选址系统 · FastAPI 评分服务" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.vendor="AISSPRO"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Shanghai \
    AI_SERVICE_HOST=0.0.0.0 \
    AI_SERVICE_PORT=8000 \
    AI_LOG_LEVEL=INFO

# libgomp1：xgboost / lightgbm 的 OpenMP 运行时（wheel 依赖）
# curl：HEALTHCHECK 探活
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ---- 1) 依赖层（单独缓存） ----
COPY 05_AI模型项目/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# ---- 2) 源码 + 脚本 + 模型产物目录 ----
COPY 05_AI模型项目/src ./src
COPY 05_AI模型项目/scripts ./scripts
COPY 05_AI模型项目/models ./models
COPY 05_AI模型项目/reports ./reports
COPY 05_AI模型项目/pyproject.toml ./pyproject.toml
# 单测随镜像分发：CI 与本地可直接在镜像内跑 `pytest tests`（PYTHONPATH=/app/src）
COPY 05_AI模型项目/tests ./tests

ENV PYTHONPATH=/app/src \
    AI_ARTIFACT_DIR=/app/models/artifacts

# ---- 3) 构建期生成模型（模型二进制不在 Git 中，必须在此训练） ----
# 训练使用 SYNTHETIC DATA（种子固定，可复现），耗时约 30 秒。
RUN mkdir -p /app/models/artifacts \
    && python models/train.py \
    && test -f /app/models/artifacts/model.joblib \
    && test -f /app/models/artifacts/metadata.json \
    && echo "AI model build ok"

# ---- 4) 非 root 运行 ----
RUN groupadd --system --gid 10002 aisspro \
    && useradd --system --uid 10002 --gid aisspro --home-dir /app --shell /usr/sbin/nologin aisspro \
    && chown -R aisspro:aisspro /app

USER 10002:10002

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["bash", "scripts/run_service.sh"]
