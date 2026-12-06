# =============================================================================
# AISSPRO 前端镜像（切片 V6）
#
# 构建上下文 = **仓库根目录**（Dockerfile 本身位于 08_基础设施/docker/，
# 也在上下文之内 —— BuildKit 不允许读取构建上下文之外的文件，故不用应用目录
# 作为上下文）：
#   docker build -f 08_基础设施/docker/frontend.Dockerfile -t aisspro/frontend:0.1.0 .
#
# 设计要点：
#   - Node 22 构建 → Nginx 静态托管（契约：前端容器内监听 80）
#   - 非 root 运行：uid 101 (nginx)；绑定 80 端口需 NET_BIND_SERVICE 能力
#     （compose 与 K8s 均已声明 cap_add / securityContext.capabilities）
#   - 无密钥：VITE_* 变量在构建期注入，镜像内不含任何 Token；
#     当前默认留空，Mapbox Token 由构建参数传入（不入库）
#   - 含 healthcheck：探测 /healthz
#   - /api 反向代理到后端，上游地址由 API_UPSTREAM 环境变量决定
#     （compose: http://backend:8080；K8s: http://backend.aisspro.svc.cluster.local:8080）
#   - 上下文裁剪见同目录 frontend.Dockerfile.dockerignore
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1：构建静态资源
# -----------------------------------------------------------------------------
FROM node:22-alpine AS build

LABEL org.opencontainers.image.title="AISSPRO Frontend" \
      org.opencontainers.image.description="AISSPRO AI智能选址系统 · Vue3 前端" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.vendor="AISSPRO"

WORKDIR /app

# pnpm 版本与前端本地开发环境一致（pnpm-lock.yaml lockfileVersion 9.0）
RUN corepack enable \
    && corepack prepare pnpm@10.30.1 --activate

# 先拷贝依赖清单，充分利用层缓存
COPY 03_前端项目/package.json 03_前端项目/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY 03_前端项目/ ./

# 构建期变量：Vite 会把 VITE_* 内联进产物。
# Mapbox Token 走构建参数传入，默认留空（无 Token 时地图组件降级，不影响构建）。
# VITE_API_BASE_URL 必须留空：前端调用点（src/utils/request.ts 的 LOGIN_PATH、
# src/api/location.ts 的 API_PREFIX）已自带 /api/v1，此处再注入会拼出 /api/v1/api/v1/...（D-009）。
ARG VITE_API_BASE_URL=
ARG VITE_MAPBOX_TOKEN=
ARG VITE_AMAP_KEY=
ARG VITE_DEMO_AUTH=false
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL} \
    VITE_MAPBOX_TOKEN=${VITE_MAPBOX_TOKEN} \
    VITE_AMAP_KEY=${VITE_AMAP_KEY} \
    VITE_DEMO_AUTH=${VITE_DEMO_AUTH}

RUN pnpm build \
    && test -f dist/index.html \
    && echo "frontend build ok: $(du -sh dist | cut -f1)"

# -----------------------------------------------------------------------------
# Stage 2：Nginx 运行时
# -----------------------------------------------------------------------------
FROM nginx:1.27-alpine AS runtime

LABEL org.opencontainers.image.title="AISSPRO Frontend" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.vendor="AISSPRO"

ENV TZ=Asia/Shanghai \
    API_UPSTREAM=http://backend:8080 \
    NGINX_ENVSUBST_OUTPUT_DIR=/etc/nginx/conf.d

# 主配置 + 可参数化的 server 片段（模板由官方 entrypoint 做 envsubst 渲染）
RUN rm -f /etc/nginx/conf.d/default.conf \
    && rm -rf /etc/nginx/templates/*

COPY 08_基础设施/docker/nginx/nginx.conf /etc/nginx/nginx.conf
COPY 08_基础设施/docker/nginx/default.conf.template /etc/nginx/templates/default.conf.template

COPY --from=build /app/dist /usr/share/nginx/html

# 非 root：nginx 官方镜像内已有 nginx 用户（uid 101）
# 需要可写：pid 文件、缓存目录、envsubst 输出目录
RUN chown -R nginx:nginx /var/cache/nginx \
    && chown -R nginx:nginx /etc/nginx/conf.d \
    && chown -R nginx:nginx /usr/share/nginx/html \
    && touch /var/run/nginx.pid \
    && chown nginx:nginx /var/run/nginx.pid

USER 101:101

EXPOSE 80

# 探活用 127.0.0.1 而非 localhost：本镜像内 busybox wget 把 localhost 解析成 ::1，
# 而 nginx 仅监听 IPv4 0.0.0.0:80（官方 entrypoint 的 IPv6 监听脚本在 envsubst 渲染
# 之前运行，拿不到 default.conf，故不会补 listen [::]:80），用 localhost 会恒定
# Connection refused → 容器永远 unhealthy（compose --wait / K8s 探针均会误判）。
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1

CMD ["nginx", "-g", "daemon off;"]
