variable "aws_region" {
  description = "Región de despliegue en AWS"
  type        = string
  default     = "us-east-2"
}

variable "environment" {
  description = "Ambiente de despliegue"
  type        = string
  default     = "prod"
}

variable "project_name" {
  description = "Prefijo para nombrar recursos AWS"
  type        = string
  default     = "logitrack"
}

variable "vpc_cidr" {
  description = "Bloque CIDR principal de la VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidr" {
  description = "Bloque CIDR de la subred pública"
  type        = string
  default     = "10.0.1.0/24"
}

variable "instance_type" {
  description = "Tipo de instancia EC2 (compatible con AWS Free Tier / Learner Lab)"
  type        = string
  default     = "t3.micro"
}

variable "admin_ip_cidr" {
  description = "Dirección IP pública del administrador en formato CIDR (ej. 200.10.20.30/32)"
  type        = string
  default     = "0.0.0.0/0"
}

variable "github_repo_url" {
  description = "URL pública del repositorio GitHub para clonar la API en el despliegue"
  type        = string
  default     = "https://github.com/TU_USUARIO/logitrack-aws-devops.git"
}
