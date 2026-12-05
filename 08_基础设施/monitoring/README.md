# AISSPRO 监控与告警

> 切片 V6 · A6 DevOps · 指标 → 告警 → 仪表盘闭环

## 一、目录结构

```
monitoring/
├── prometheus/
│   └── alerts.yml                        # 告警规则（唯一事实来源）
├── grafana/
│   └── dashboards/
│       └── aisspro-overview.json         # Grafana 仪表盘（可直接导入）
└── README.md
```

- 本地 V0 compose 通过 bind mount 挂载 `monitoring/prometheus/alerts.yml`：
  `docker/prometheus/prometheus.yml` 的 `rule_files` 指向 `/etc/prometheus/alerts.yml`。
- K8s 环境由 `kubernetes/monitoring.yaml` 的 `PrometheusRule` CR 承载（内容与上表同源）。

## 二、告警规则总览

规则文件：`monitoring/prometheus/alerts.yml`，共 5 个规则组。

### 1. 资源水位 `aisspro-resource`

| 告警 | 条件 | 级别 | 持续 |
|---|---|---|---|
| `AissproHighCpuUsage` | CPU 使用率 > 85%（占 limits） | warning | 10m |
| `AissproCriticalCpuUsage` | CPU 使用率 > 95% | critical | 5m |
| `AissproHighMemoryUsage` | 内存工作集 > 90%（占 limits） | warning | 10m |
| `AissproPodMemoryLimitExceeded` | 内存已超 limits（将被 OOMKill） | critical | 2m |
| `AissproNodeDiskSpaceLow` | 节点磁盘可用 < 15% | warning | 15m |

### 2. API 延迟 `aisspro-api-latency`

| 告警 | 条件 | 级别 | 持续 |
|---|---|---|---|
| `AissproApiLatencyP95High` | P95 > 2s | warning | 5m |
| `AissproApiLatencyP99Critical` | P99 > 5s（**突破合同验收基线 ≤5s**） | critical | 5m |
| `AissproAiServiceLatencyHigh` | AI 服务 P95 > 3s | warning | 5m |
| `AissproEvaluationTimeout` | `POST /api/v1/locations/evaluate` 出现 5xx | critical | 1m |

### 3. API 错误率 `aisspro-api-errors`

| 告警 | 条件 | 级别 | 持续 |
|---|---|---|---|
| `AissproApiErrorRateHigh` | 5xx 比例 > 5% | warning | 5m |
| `AissproApiErrorRateCritical` | 5xx 比例 > 15% | critical | 3m |
| `AissproAiServiceErrorRateHigh` | AI 服务 5xx 比例 > 5% | warning | 5m |

### 4. 数据库连接池 `aisspro-db-pool`

| 告警 | 条件 | 级别 | 持续 |
|---|---|---|---|
| `AissproDbPoolNearlyExhausted` | HikariCP 活跃/上限 > 80% | warning | 5m |
| `AissproDbPoolExhausted` | HikariCP 活跃/上限 > 95% | critical | 3m |
| `AissproDbPoolAcquireTimeout` | 取连接平均耗时 > 1s | critical | 5m |
| `AissproPostgresDown` | `pg_up == 0` | critical | 2m |

### 5. 可用性 `aisspro-availability`

| 告警 | 条件 | 级别 | 持续 |
|---|---|---|---|
| `AissproTargetDown` | `up == 0` | critical | 5m |
| `AissproPodCrashLooping` | 10 分钟内重启 > 3 次 | critical | 5m |
| `AissproDeploymentReplicasUnavailable` | 不可用副本 > 0 | warning | 5m |
| `AissproHpaMaxedOut` | HPA 已达 maxReplicas | warning | 10m |

## 三、指标来源

| 指标前缀 | 来源 | 启用方式 |
|---|---|---|
| `http_server_requests_seconds_*` | 后端 Spring Boot Actuator（micrometer） | **需 @Backend 在 `application.yml` 的 `management.endpoints.web.exposure.include` 中加入 `prometheus`** |
| `hikaricp_connections_*` | 后端 Actuator（HikariCP 连接池） | 同上 |
| `jvm_memory_*` / `process_cpu_usage` | 后端 Actuator（JVM） | 同上 |
| `container_*` / `kube_*` | cAdvisor + kube-state-metrics | K8s 集群自带 |
| `up` | Prometheus 抓取自身 | 自动 |
| `pg_up` | postgres_exporter | 需额外部署 exporter |

> ⚠️ **需要 @Backend 配合**：`management.endpoints.web.exposure.include` 当前为 `health,info`，
> 未含 `prometheus`，因此后端相关的延迟/错误率/连接池规则暂时无法取到数据。
> 这是后端一行配置变更，已列入 A6 的待配合清单。

## 四、Grafana 仪表盘导入

```bash
# 1) 启动本地依赖（已包含 Grafana）
cd 08_基础设施/docker && docker compose up -d grafana prometheus

# 2) 打开 http://localhost:3000 （默认 admin / dev_only_change_me，仅本地开发）

# 3) 导入仪表盘
#    Grafana → Dashboards → New → Import → Upload JSON file
#    选择 monitoring/grafana/dashboards/aisspro-overview.json
#    数据源选择 Prometheus
```

仪表盘包含 4 个指标卡 + 6 张时序图：

| 面板 | 内容 |
|---|---|
| 服务可达性 | 各 target 的 up 状态 |
| 后端 API P95 延迟 | 与验收基线 5s 对照 |
| 后端 5xx 错误率 | 百分比阈值 5% / 15% |
| DB 连接池使用率 | 阈值 80% / 95% |
| API 延迟分位数（按 URI） | P50 / P95 / P99 |
| 请求速率（按状态码） | 2xx / 4xx / 5xx |
| 容器 CPU 使用率 | 阈值 85% |
| 容器内存使用率 | 阈值 90% |
| HikariCP 连接池 | 活跃 / 空闲 / 上限 / 等待中 |
| HPA 副本数 | 当前副本 vs maxReplicas |

UID 固定为 `aisspro-overview`，可重复导入（覆盖）。

## 五、K8s 环境接入

```bash
# Prometheus Operator 需要 CRD；kube-prometheus-stack 已内置
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

# 应用告警规则与抓取配置
kubectl apply -k 08_基础设施/kubernetes/
```

`kubernetes/monitoring.yaml` 提供 `ServiceMonitor`（抓取三个应用服务）与 `PrometheusRule`（告警）。

## 六、告警通知渠道

**本迭代尚未接入通知渠道**（Slack / 钉钉 / 邮件 webhook 属「对外暴露面 + 第三方服务」范畴，
须经 Chief 决策并转产品负责人批准）。当前告警仅在 Prometheus 的 Alerts 页面可见。

## 七、待办

| 项 | 责任方 | 状态 |
|---|---|---|
| `management.endpoints.web.exposure.include` 增加 `prometheus` | @Backend | 待配合 |
| 部署 postgres_exporter / redis_exporter | A6 | 下一迭代 |
| 告警通知渠道接入 | Chief 决策 | 待审批 |
| 接入 ELK / 日志采集（评审问题 15 日志审计） | A2 + A6 | 延后 |
