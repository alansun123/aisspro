# =============================================================================
# 【指针文件 · 不可用于构建】AISSPRO 后端服务镜像
#
# 本文件已于 2026-12-06（A2 Backend）降级为指针说明，**不包含任何构建阶段**。
# 直接执行 `docker build .` 或 `docker build -f 04_后端项目/Dockerfile .` 会以
# 「no build stage in current context」失败 —— 这是刻意保留的显式信号。
#
# -----------------------------------------------------------------------------
# 镜像构建的唯一事实来源（SSOT）：
#     08_基础设施/docker/backend.Dockerfile
#
# 构建上下文**必须是仓库根**（不是 04_后端项目/）：
#
#     cd <仓库根>
#     docker build -f 08_基础设施/docker/backend.Dockerfile -t aisspro/backend:0.1.0 .
#
# 原因：SSOT 内的 COPY 指令按仓库根相对路径书写
#     COPY 04_后端项目/pom.xml ./
#     COPY 04_后端项目/src ./src
# 若把上下文设成 04_后端项目/，上述路径将无法解析。
#
# 配套 .dockerignore：08_基础设施/docker/backend.Dockerfile.dockerignore
# 镜像编排：        08_基础设施/docker/docker-compose.full.yml
# CI 构建与审计：   .github/workflows/ci.yml（Build Images / Image Audit 两步）
# 归属：            镜像制作与编排由 @DevOps（08_基础设施）负责。
#
# 降级原因：本文件原先按「目录上下文」书写（`COPY pom.xml ./`、`COPY src ./src`），
# 与仓库根上下文的 SSOT 不兼容，会误导后续开发者按错误上下文构建出与 CI 不一致的镜像。
# 保留文件而非删除，是为了让历史引用（文档、笔记中的路径）仍能落到明确说明上。
# =============================================================================
