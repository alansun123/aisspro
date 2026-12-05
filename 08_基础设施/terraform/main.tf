# =============================================================================
# AISSPRO Terraform —— 主配置（测试环境骨架）
#
# 组成：
#   1. VPC + 私网子网 + 路由（默认无公网出口）
#   2. EKS 托管集群 + 托管节点组
#   3. 命名空间与 OIDC（供 Prometheus/Grafana 做 IRSA 之类的接入预留）
# =============================================================================

locals {
  name = "${var.project_name}-${var.environment}"

  tags = merge(var.tags, {
    Name = local.name
  })
}

# -----------------------------------------------------------------------------
# 1. VPC 与子网
# -----------------------------------------------------------------------------
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.13"

  name = local.name
  cidr = var.vpc_cidr

  azs             = var.availability_zones
  private_subnets = var.availability_zones
  public_subnets  = []          # 测试环境不建公网子网
  database_subnets = var.availability_zones

  enable_nat_gateway     = var.enable_nat_gateway
  single_nat_gateway     = true
  one_nat_gateway_per_az = false

  enable_dns_hostnames = true
  enable_dns_support   = true

  # 不创建 VPC 默认安全组的宽松规则
  manage_default_security_group = true
  default_security_group_vpc_id = module.vpc.vpc_id

  tags = local.tags
}

# -----------------------------------------------------------------------------
# 2. EKS 集群
# -----------------------------------------------------------------------------
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.31"

  cluster_name    = local.name
  cluster_version = var.cluster_version

  cluster_endpoint_public_access  = var.cluster_endpoint_public_access
  cluster_endpoint_private_access = var.cluster_endpoint_private_access

  cluster_addons = {
    coredns                = { most_recent = true }
    kube-proxy             = { most_recent = true }
    vpc-cni                = { most_recent = true }
    metrics-server         = { most_recent = true }
    # 监控栈（Prometheus Operator / Grafana）由 Helm 安装，见 monitoring/README.md
  }

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  eks_managed_node_group_general = {
    ami_type       = "AL2023_x86_64_STANDARD"
    instance_types = var.node_instance_types
    capacity_type  = "ON_DEMAND"

    min_size     = var.node_min_size
    max_size     = var.node_max_size
    desired_size = var.node_desired_size

    labels = {
      role = "general"
    }
  }

  tags = local.tags
}

# -----------------------------------------------------------------------------
# 3. 业务命名空间
# -----------------------------------------------------------------------------
resource "kubernetes_namespace" "aisspro" {
  metadata {
    name = "aisspro"

    labels = {
      "app.kubernetes.io/part-of"  = "aisspro"
      "environment"                 = var.environment
      "pod-security.kubernetes.io/enforce" = "restricted"
    }
  }

  depends_on = [module.eks]
}

# -----------------------------------------------------------------------------
# 4. 应用级 Secret（值来自变量，**不入 Terraform state 的明文**；
#    生产建议改用 Sealed Secrets / External Secrets）
# -----------------------------------------------------------------------------
resource "kubernetes_secret" "aisspro" {
  metadata {
    name      = "aisspro-secrets"
    namespace = kubernetes_namespace.aisspro.metadata.name
  }

  type = "Opaque"

  data = {
    postgres-password   = var.db_password
    jwt-secret          = var.jwt_secret
    auth-users          = var.auth_users
    minio-root-user     = var.minio_root_user
    minio-root-password = var.minio_root_password
  }

  depends_on = [module.eks]
}
