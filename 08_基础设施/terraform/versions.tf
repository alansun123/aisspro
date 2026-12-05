# =============================================================================
# AISSPRO Terraform —— 测试环境基础设施骨架
#
# 目标：把测试环境的「网络 + K8s 集群 + 节点池」以 IaC 方式固化，
#       应用层（Deployment/Service/HPA 等）仍由 08_基础设施/kubernetes/ 管理，
#       两者的衔接点见 outputs.tf 与 kubernetes/README.md。
#
# 安全边界（与团队章程第四章一致）：
#   - 子网默认**无公网 IP**；NAT 网关默认关闭，公网出口需显式开启并经审批；
#   - 集群端点与节点组默认仅私网可达；
#   - 所有敏感值走 variables，不写死在 tf 文件里；
#   - 本目录**尚未在任何环境 apply 过**，属骨架交付。
# =============================================================================

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.31"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.14"
    }
  }

  # 远端状态：使用 S3 + DynamoDB 锁；bucket 由平台侧预置
  # backend "s3" {
  #   bucket         = "aisspro-tfstate"
  #   key            = "test/terraform.tfstate"
  #   region         = "cn-shanghai"
  #   dynamodb_table = "aisspro-tfstate-lock"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "aisspro"
      Environment = var.environment
      ManagedBy   = "terraform"
      Owner       = "devops"
    }
  }
}

# Kubernetes / Helm provider 通过 kubeconfig 接入由本模块创建的集群
provider "kubernetes" {
  host                   = module.eks.cluster_endpoint
  cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)
  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", module.eks.cluster_name]
  }
}
