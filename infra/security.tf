# ───────────────────────────────────────────────────────────────
# security.tf — Dedicated security groups for EKS ↔ RDS
# ───────────────────────────────────────────────────────────────

# Security group for RDS — only allows traffic from EKS nodes
resource "aws_security_group" "rds" {
  name_prefix = "${var.project_name}-rds-"
  description = "Security group for RDS — allows PostgreSQL from EKS only"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "PostgreSQL from EKS nodes"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_eks_cluster.main.vpc_config[0].cluster_security_group_id]
  }

  egress {
    description = "Allow all outbound"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.common_tags, {
    Name        = "${var.project_name}-rds-sg"
    Environment = var.environment
  })

  lifecycle {
    create_before_destroy = true
  }
}

# Security group for EKS worker nodes — additional rules
resource "aws_security_group" "eks_workers" {
  name_prefix = "${var.project_name}-eks-workers-"
  description = "Additional security group for EKS worker nodes"
  vpc_id      = aws_vpc.main.id

  # Allow all traffic from within the same SG (inter-pod communication)
  ingress {
    description = "Self — inter-pod traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    self        = true
  }

  # Allow traffic from EKS control plane
  ingress {
    description     = "Control plane to workers"
    from_port       = 1025
    to_port         = 65535
    protocol        = "tcp"
    security_groups = [aws_eks_cluster.main.vpc_config[0].cluster_security_group_id]
  }

  egress {
    description = "Allow all outbound"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.common_tags, {
    Name        = "${var.project_name}-eks-workers-sg"
    Environment = var.environment
  })

  lifecycle {
    create_before_destroy = true
  }
}

# Security group for the Backstage portal ALB
resource "aws_security_group" "portal_alb" {
  name_prefix = "${var.project_name}-portal-alb-"
  description = "Security group for Backstage portal ALB"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS from internet"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP from internet (redirect to HTTPS)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Allow all outbound"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.common_tags, {
    Name        = "${var.project_name}-portal-alb-sg"
    Environment = var.environment
  })

  lifecycle {
    create_before_destroy = true
  }
}
