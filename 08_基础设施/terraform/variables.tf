# =============================================================================
# AISSPRO Terraform —— 变量定义
# 所有敏感变量**不设默认值**，强制调用方显式传入（TF_VAR_ 环境变量或 tfvars）。
# =============================================================================

variable "aws_region" {
  description = "测试环境所在区域"
  type        = string
  default     = "cn-shanghai"
}

variable "environment" {
  description = "环境标识"
  type        = string
  default     = "test"
}

variable "project_name" {
  description = "资源名前缀"
  type        = string
  default     = "aisspro"
}

variable "vpc_cidr" {
  description = "VPC 网段（私网）"
  type        = string
  default     = "10.60.0.0/16"
}

variable "availability_zones" {
  description = "可用区列表"
  type        = list(string)
  default     = ["cn-shanghai-2a", "cn-shanghai-2b", "cn-shanghai-2c"]
}

variable "enable_nat_gateway" {
  description = <<-EOT
    是否创建 NAT 网关（提供公网出口）。
    默认 false —— 测试环境默认**无公网出口**。
    开启属「网络暴露面」变更，须经 Chief 决策并转产品负责人批准。
  EOT
  type        = bool
  default     = false
}

variable "cluster_version" {
  description = "K8s 版本"
  type        = string
  default     = "1.31"
}

variable "cluster_endpoint_public_access" {
  description = "是否开放集群公网端点（默认关闭）"
  type        = bool
  default     = false
}

variable "cluster_endpoint_private_access" {
  description = "是否启用集群私网端点"
  type        = bool
  default     = true
}

variable "node_instance_types" {
  description = "工作节点实例类型"
  type        = list(string)
  default     = ["m5.large", "m5a.large"]
}

variable "node_min_size" {
  description = "节点组最小容量"
  type        = number
  default     = 2
}

variable "node_max_size" {
  description = "节点组最大容量"
  type        = number
  default     = 6
}

variable "node_desired_size" {
  description = "节点组期望容量"
  type        = number
  default     = 3
}

variable "node_disk_size" {
  description = "节点磁盘大小（GiB）"
  type        = number
  default     = 100
}

variable "tags" {
  description = "附加标签"
  type        = map(string)
  default     = {}
}

# ---------- 敏感变量：不设默认值 ----------
variable "db_password" {
  description = "业务库口令（敏感，走 TF_VAR_db_password）"
  type        = string
  sensitive   = true
}

variable "jwt_secret" {
  description = "后端 JWT 签名密钥（敏感，至少 32 字符）"
  type        = string
  sensitive   = true
}

variable "minio_root_password" {
  description = "对象存储 root 口令（敏感）"
  type        = string
  sensitive   = true
}

variable "minio_root_user" {
  description = "对象存储 root 用户名"
  type        = string
  default     = "aisspro"
}

variable "auth_users" {
  description = "后端登录用户，格式 username:bcryptHash（**只存哈希，绝不存明文口令**）"
  type        = string
  sensitive   = true
}
