# AISSPRO Kubernetes 编排（测试环境）

> 切片 V6 · A6 DevOps · **仅测试环境**，不含生产配置

## 一、清单结构

```
kubernetes/
├── namespace.yaml          # 命名空间（带 Pod Security restricted 标签）
├── dependencies.yaml       # PostGIS / Redis / 对象存储 / ES 的 StatefulSet + Service + PVC
├── backend.yaml            # 后端：ConfigMap + Deployment + Service + HPA
├── ai-service.yaml         # AI 服务：ConfigMap + Deployment + Service + HPA
├── frontend.yaml           # 前端：ConfigMap + Deployment + Service + HPA
├── ingress.yaml            # 测试环境入口路由（.local 内网域名 + 自签证书）
├── monitoring.yaml         # ServiceMonitor + PrometheusRule（Prometheus Operator）
├── secrets.example.yaml    # Secret 结构示例（占位符，**不 apply**）
└── kustomization.yaml      # 聚合入口
```

## 二、端口与契约

| 服务 | 容器端口 | Service 端口 | 探活路径 |
|---|---|---|---|
| backend | 8080 | 8080 | `/actuator/health` |
| ai-service | 8000 | 8000 | `/health`（三态：healthy / degraded / unhealthy） |
| frontend | 80 | 80 | `/healthz` |
| postgis | 5432 | 5432 | `pg_isready` |
| redis | 6379 | 6379 | `redis-cli ping` |
| minio（Silo） | 9000 / 9001 | 9000 / 9001 | `/minio/health/live` |
| elasticsearch | 9200 | 9200 | `/_cluster/health` |

Service 名与本地 compose **保持一致**，应用侧连接地址无需区分环境。

## 三、安全基线

| 基线 | 实现 |
|---|---|
| 非 root | 每个 Pod `runAsNonRoot: true` + 固定 uid（backend 10001 / ai 10002 / frontend 101 / 依赖 999–1000） |
| 禁止提权 | 所有容器 `allowPrivilegeEscalation: false` |
| 最小能力 | 默认 `capabilities.drop: ["ALL"]`；前端仅额外加 `NET_BIND_SERVICE`（绑定 80 端口所需） |
| 只读根文件系统 | 应用容器 `readOnlyRootFilesystem: true` + emptyDir 挂载可写目录 |
| seccomp | `seccompProfile.type: RuntimeDefault` |
| 网络暴露 | **不暴露公网**：Service 全为 ClusterIP；Ingress 只在测试环境用 `.local` 域名 + 自签证书 |
| 密钥 | 只走 Secret（`aisspro-secrets`），仓库内仅存 `secrets.example.yaml` 占位结构 |
| Pod Security | 命名空间带 `pod-security.kubernetes.io/enforce: restricted` |

> 真实域名、真实证书、K8s RBAC 与网络策略属「访问控制与网络暴露面」范畴，
> 须由 Chief 决策并转产品负责人批准后实施。

## 四、探活与弹性

### 探活语义

| 服务 | startupProbe | livenessProbe | readinessProbe |
|---|---|---|---|
| backend | HTTP `/actuator/health`，最多等 5 分钟 | HTTP `/actuator/health` | HTTP `/actuator/health` |
| ai-service | HTTP `/health`，最多等 5 分钟 | HTTP `/health`（**HTTP 200 即存活**） | **exec**：`curl /health \| grep '"status":"healthy"'` |
| frontend | HTTP `/healthz` | HTTP `/healthz` | HTTP `/healthz` |

> **AI 服务的 readiness 为什么用 exec**：
> 模型未加载时 `/health` 仍返回 200（状态 `degraded`），HTTP 探针无法区分，
> 会把未就绪的 Pod 提前纳入 Service 导致调用失败；
> readiness 必须校验响应体中的 `status == "healthy"`。
> 而 liveness 必须只看 HTTP 200 —— 否则模型缺失会导致 Pod 被反复重启。

### HPA 参数

| 服务 | min | max | CPU 目标 | 内存目标 | 缩容稳定窗口 |
|---|---|---|---|---|---|
| backend | 2 | 6 | 70% | 80% | 300s |
| ai-service | 2 | 6 | 70% | 80% | 300s |
| frontend | 2 | 5 | 70% | — | 300s |

### 资源 requests / limits

| 服务 | requests | limits |
|---|---|---|
| backend | 500m / 768Mi | 1 / 1Gi |
| ai-service | 500m / 1Gi | 2 / 2Gi |
| frontend | 100m / 128Mi | 500m / 256Mi |
| postgis | 500m / 1Gi | 2 / 2Gi |
| redis | 100m / 256Mi | 500m / 512Mi |
| minio | 200m / 512Mi | 1 / 1Gi |
| elasticsearch | 500m / 2Gi | 2 / 2Gi |

## 五、部署步骤

```bash
# 0) 准备 Secret（真实密钥不进仓库）
kubectl -n aisspro create secret generic aisspro-secrets \
  --from-literal=postgres-password='...' \
  --from-literal=jwt-secret='...' \
  --from-literal=auth-users='admin:$2y$10$...' \
  --from-literal=minio-root-user='...' \
  --from-literal=minio-root-password='...'

# 1) 先建命名空间（其余资源依赖它）
kubectl apply -f 08_基础设施/kubernetes/namespace.yaml

# 2) 应用全部清单
kubectl apply -k 08_基础设施/kubernetes/

# 3) 校验
kubectl -n aisspro get deploy,sts,svc,hpa
kubectl -n aisspro rollout status deploy/backend
kubectl -n aisspro rollout status deploy/ai-service
kubectl -n aisspro rollout status deploy/frontend
```

> `secrets.example.yaml` 默认**不在** kustomization 的 resources 中（其中是占位符）。

## 六、校验清单

```bash
# 资源与弹性
kubectl -n aisspro get hpa
kubectl -n aisspro describe hpa backend | tail -20

# 配置来源核对（敏感项应来自 Secret 而非 ConfigMap）
kubectl -n aisspro get cm backend-config -o yaml

# 探活
kubectl -n aisspro exec deploy/backend -- curl -fsS localhost:8080/actuator/health
kubectl -n aisspro exec deploy/ai-service -- curl -fsS localhost:8000/health

# 非 root 校验
kubectl -n aisspro get pod -l app.kubernetes.io/name=backend \
  -o jsonpath='{.items[0].spec.containers[0].securityContext}'
```

## 七、未包含内容（需审批）

| 项 | 原因 |
|---|---|
| NetworkPolicy | 属「访问控制与网络暴露面」，须审批 |
| K8s RBAC / ServiceAccount 细粒度授权 | 属「鉴权·越权」，须审批 |
| 真实域名与 TLS 证书签发 | 属「密钥·证书」，须审批 |
| 镜像仓库（GHCR）与拉取凭据 | 属「凭据对外暴露」，须审批；当前镜像 tag 直接写死在清单中 |
| PDB / 网络策略 / 拓扑分布约束 | 下一迭代补充 |
