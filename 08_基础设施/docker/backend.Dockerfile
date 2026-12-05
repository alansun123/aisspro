# =============================================================================
# AISSPRO 后端服务镜像（切片 V6）
#
# 构建上下文 = **仓库根**（本 Dockerfile 只读引用，不修改他人目录）：
#   docker build -f 08_基础设施/docker/backend.Dockerfile -t aisspro/backend:0.1.0 .
#
# 设计要点：
#   - 多阶段构建：maven:3.9-eclipse-temurin-17 编译 → eclipse-temurin:17-jre-jammy 运行
#     （本机无需安装 JDK/Maven，符合团队章程「纯 Docker 构建」决策）
#   - 上下文为仓库根，配合 08_基础设施/docker/backend.Dockerfile.dockerignore
#     排除保密材料（01_合同与需求）与构建垃圾
#   - 非 root 运行：uid 10001 的 app 用户，无 shell 提权路径
#   - 无密钥：镜像内不含任何口令/Token/Secret，全部由环境变量或 K8s Secret 注入
#   - 含 healthcheck：探测 /actuator/health
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1：编译
# -----------------------------------------------------------------------------
FROM maven:3.9-eclipse-temurin-17 AS build

WORKDIR /build

# 先只拷贝 pom.xml，充分利用 Docker 层缓存下载依赖
COPY 04_后端项目/pom.xml ./
RUN mvn -B -q dependency:go-offline

# 再拷贝源码并打包（测试在 CI 流水线中单独执行，镜像构建不重复跑）
COPY 04_后端项目/src ./src
RUN mvn -B -q clean package -DskipTests

# -----------------------------------------------------------------------------
# Stage 2：运行时
# -----------------------------------------------------------------------------
FROM eclipse-temurin:17-jre-jammy AS runtime

LABEL org.opencontainers.image.title="AISSPRO Backend" \
      org.opencontainers.image.description="AISSPRO AI智能选址系统 · Spring Boot 3 业务服务" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.vendor="AISSPRO"

# curl 供 HEALTHCHECK 探活使用（jammy 基础镜像默认不带）
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# 非 root 用户：固定 uid/gid，便于 K8s runAsUser 与 NFS 卷挂载对齐
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app

ENV TZ=Asia/Shanghai \
    SPRING_PROFILES_ACTIVE=local \
    JAVA_OPTS="-XX:MaxRAMPercentage=75 -XX:+UseContainerSupport -XX:+ExitOnOutOfMemoryError"

# 应用产物由 root 复制后立即移交 app 用户，避免运行期可写
COPY --from=build --chown=app:app /build/target/aisspro-backend-*.jar /app/app.jar

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS http://localhost:8080/actuator/health || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
