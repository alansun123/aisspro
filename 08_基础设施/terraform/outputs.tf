# =============================================================================
# AISSPRO Terraform —— 输出
# 输出值供 CI / kubectl / Helm 接入使用
# =============================================================================

output "vpc_id" {
  description = "VPC ID"
  value       = module.vpc.vpc_id
}

output "private_subnet_ids" {
  description = "私网子网 ID 列表"
  value       = module.vpc.private_subnets
}

output "cluster_name" {
  description = "EKS 集群名"
  value       = module.eks.cluster_name
}

output "cluster_endpoint" {
  description = "K8s API Server 端点"
  value       = module.eks.cluster_endpoint
}

output "cluster_version" {
  description = "K8s 版本"
  value       = module.eks.cluster_version
}

output "node_group_name" {
  description = "托管节点组名"
  value       = module.eks.eks_managed_node_group_general["general"].node_group_name
}

output "kubeconfig_command" {
  description = "生成 kubeconfig 的命令"
  value       = "aws eks update-kubeconfig --region ${var.aws_region} --name ${module.eks.cluster_name}"
}

output "namespace" {
  description = "业务命名空间"
  value       = kubernetes_namespace.aisspro.metadata.name
}

# 敏感值一律 **不输出**
output "note" {
  description = "安全提示"
  value       = "敏感值（db_password / jwt_secret / minio 口令）不输出到 stdout，请用 TF_VAR_ 注入。"
}
