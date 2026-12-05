# =============================================================================
# AISSPRO 后端服务镜像
#
# 构建（在 04_后端项目/ 下执行）：
#   docker build -t aisspro-backend:0.1.0 .
#
# 运行（密钥一律通过环境变量注入，禁止写入镜像）：
#   docker run --rm -p 8080:8080 \
#     -e POSTGRES_HOST=host.docker.internal \
#     -e POSTGRES_PASSWORD=... \
#     -e JWT_SECRET=... \
#     -e AUTH_USERS='admin:$2a$10$...' \
#     -e AI_SERVICE_URL=http://host.docker.internal:8000 \
#     aisspro-backend:0.1.0
#
# 镜像制作与编排由 @DevOps（08_基础设施）负责，本文件仅提供可构建的最小镜像。
# =============================================================================

FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /build

# 先拷贝 pom 以充分利用 Docker 层缓存
COPY pom.xml .
RUN mvn -B -q dependency:go-offline

COPY src ./src
RUN mvn -B -q clean package -DskipTests

FROM eclipse-temurin:17-jre-jammy
WORKDIR /app

ENV TZ=Asia/Shanghai \
    SPRING_PROFILES_ACTIVE=local \
    JAVA_OPTS="-XX:MaxRAMPercentage=75 -XX:+UseContainerSupport"

COPY --from=build /build/target/aisspro-backend-*.jar /app/app.jar

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://localhost:8080/actuator/health || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
