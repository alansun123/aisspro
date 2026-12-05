# AISSPRO 日志格式规范落地说明

> 依据：`00_项目管理/01_Agent团队章程.md` 3.3 日志规范
> 负责人：@DevOps（A6）｜适用：切片 V0（依赖服务）、切片 V6（三应用）

## 一、统一格式

```
[时间] [级别] [模块] [用户] [请求ID] 消息
```

| 字段 | 说明 | 取值示例 |
|---|---|---|
| 时间 | ISO-8601 带时区 | `2026-12-05T13:42:07+08:00` |
| 级别 | 日志级别 | `INFO` / `WARN` / `ERROR` / `DEBUG` |
| 模块 | 产生日志的组件 | `backend` / `ai-service` / `frontend` / `postgis` |
| 用户 | 触发请求的用户标识；匿名或系统任务用 `-` | `admin` / `-` |
| 请求ID | 贯穿一次请求的唯一 ID，用于跨服务串联 | `a1b2c3d4e5f6` |

## 二、落地方式（各层职责）

| 层 | 实现 | 归属 |
|---|---|---|
| 后端 | Logback pattern 在 `04_后端项目/src/main/resources/application.yml` 中定义，容器 stdout 直出 | A2 |
| AI 服务 | Python `logging` 格式化输出，容器 stdout 直出 | A3 |
| 前端 | Nginx `log_format aisspro`，与后端字段对齐，额外输出 `request_id` 与 `rt` | A6 |
| 依赖服务 | 官方镜像原生日志（PostgreSQL / Redis / ES 等）保持镜像默认格式；采集侧统一收集 stdout 后由采集器补齐时间与模块字段 | A6 |
| 采集 | 基础设施预留 stdout 采集路径：Prometheus 只采指标，日志由后续 ELK / 日志采集器接入 | A6 |

## 三、请求 ID 传递链路

1. Nginx 为每个请求生成 `$request_id`，并通过 `X-Request-Id` 请求头下传后端；
2. 后端从 `X-Request-Id` 取值写入日志 MDC，响应头回写同一值；
3. 前端在发起请求时携带后端返回的 `X-Request-Id`，便于前端控制台与后端日志对齐；
4. AI 服务作为后端的内部调用方，由后端在调用上下文中透传请求 ID。

## 四、容器日志配置

compose 与 K8s 统一使用 `json-file` 驱动并限制单文件大小：

```yaml
logging:
  driver: json-file
  options:
    max-size: "10m"
    max-file: "3"
```

K8s 侧应用 Deployment（backend / ai-service / frontend）的容器 spec 均带同名 `logging` 配置，
避免节点磁盘被日志撑满；依赖服务的 StatefulSet 使用集群（kubelet）默认轮转策略。

## 五、落地检查清单

- [x] 后端 Logback pattern 含时间/级别/模块/用户/请求ID 五要素（A2 提供）
- [x] AI 服务日志格式与后端一致（A3 提供）
- [x] Nginx access log 含 request_id 与上游状态码（A6 提供）
- [x] compose / K8s 均配置日志轮转（A6 提供）
- [ ] ELK / 日志采集器接入（后续迭代，不在 Sprint 1 范围）
