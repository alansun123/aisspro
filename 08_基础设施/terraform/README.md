# AISSPRO Terraform —— 测试环境基础设施

> 切片 V6 · A6 DevOps · **骨架交付，尚未在任何环境 apply 过**

## 一、职责与边界

| 项 | 说明 |
|---|---|
| 管辖范围 | VPC / 子网 / 路由、EKS 集群与托管节点组、命名空间、应用级 Secret 对象 |
| 不管辖 | 应用 Deployment / Service / HPA / Ingress —— 由 `08_基础设施/kubernetes/` 用 K8s 清单管理（`kubectl apply -k`） |
| 不做的事 | 不创建真实域名与证书、不开公网端口、不推送镜像、不执行正式部署 |

## 二、目录结构

```
terraform/
├── versions.tf              # terraform 版本约束 + provider 声明（版本全部固定）
├── variables.tf             # 变量定义（敏感变量无默认值，强制显式传入）
├── main.tf                  # VPC + EKS + 命名空间 + Secret
├── outputs.tf               # 输出（敏感值一律不输出）
├── terraform.tfvars.example # 调用示例
└── README.md
```

## 三、安全基线

| 基线 | 实现 |
|---|---|
| 无公网暴露 | `public_subnets = []`；`enable_nat_gateway` 默认 `false`；集群公网端点默认关闭 |
| 密钥不落 state | 敏感变量均标记 `sensitive`，通过 `TF_VAR_*` 环境变量注入；生产建议改用 Sealed Secrets / External Secrets |
| 固定版本 | 所有 provider 与 module 均使用 `~>` 版本约束，不使用 latest |
| 资源打标 | `Project` / `Environment` / `ManagedBy` / `Owner` 统一标签，便于成本归集与清理 |

> **开启 NAT 网关或集群公网端点属「网络暴露面」变更**（看板四·二第②类），
> 须由 Chief 决策并转产品负责人批准后再将对应 variable 置为 `true`。

## 四、使用方式

```bash
cd 08_基础设施/terraform

# 1) 准备变量（敏感值用环境变量注入，不要写进 tfvars 文件并提交）
export TF_VAR_db_password='...'
export TF_VAR_jwt_secret='...'
export TF_VAR_minio_root_password='...'
export TF_VAR_auth_users='admin:$2y$10$...'

# 2) 初始化
terraform init

# 3) 计划
terraform plan -var-file=terraform.tfvars.example

# 4) 应用（**须先获 Chief 批准**；本目录为骨架，默认不应在无审批情况下执行）
terraform apply -var-file=terraform.tfvars.example
```

远端 state 在 `versions.tf` 中以注释形式给出（需预置 S3 bucket 与 DynamoDB 锁表），
启用前请由平台侧创建并开启服务端加密。

## 五、与应用清单的衔接

```bash
# 1) 取 kubeconfig
aws eks update-kubeconfig --region cn-shanghai --name aisspro-test

# 2) 应用 K8s 清单（Deployment/Service/ConfigMap/Ingress/HPA）
kubectl apply -k 08_基础设施/kubernetes/

# 3) 校验
kubectl -n aisspro get deploy,svc,hpa
```

## 六、当前状态与后续

| 项 | 状态 |
|---|---|
| `terraform init/validate` | 待在本机安装 Terraform 后执行（本机暂无 terraform 二进制，属「系统级软件安装」，须先报 Chief） |
| 实际 apply | **未执行**（属生产/云资源操作，须审批） |
| 监控栈 | Prometheus Operator + Grafana 以 Helm 安装，见 `08_基础设施/monitoring/README.md` |
