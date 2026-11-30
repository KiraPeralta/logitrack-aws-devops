data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}

resource "aws_instance" "api_server" {
  ami                    = data.aws_ami.amazon_linux_2023.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.api_sg.id]
  iam_instance_profile   = aws_iam_instance_profile.ec2_profile.name

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_size = 8
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = <<-EOF
              #!/bin/bash
              set -e
              dnf update -y
              dnf install -y git python3.11 python3.11-pip nginx

              mkdir -p /opt/logitrack
              git clone ${var.github_repo_url} /opt/logitrack

              cd /opt/logitrack/app
              python3.11 -m pip install --upgrade pip
              python3.11 -m pip install -r requirements.txt

              cat <<SERVICE > /etc/systemd/system/logitrack.service
              [Unit]
              Description=LogiTrack FastAPI Incident Service
              After=network.target

              [Service]
              User=root
              WorkingDirectory=/opt/logitrack/app
              Environment="AWS_REGION=${var.aws_region}"
              Environment="SSM_PARAM_NAME=/${var.project_name}/${var.environment}/api_key"
              Environment="LOG_GROUP_NAME=/aws/ec2/${var.project_name}-api"
              Environment="ENABLE_SSM=true"
              Environment="ENABLE_CLOUDWATCH=true"
              ExecStart=/usr/bin/python3.11 -m uvicorn main:app --host 0.0.0.0 --port 8000
              Restart=always

              [Install]
              WantedBy=multi-user.target
              SERVICE

              cat <<NGINX > /etc/nginx/conf.d/logitrack.conf
              server {
                  listen 80;
                  server_name _;
                  location / {
                      proxy_pass http://127.0.0.1:8000;
                      proxy_set_header Host \$host;
                      proxy_set_header X-Real-IP \$remote_addr;
                  }
              }
              NGINX

              systemctl daemon-reload
              systemctl enable --now logitrack
              systemctl enable --now nginx
              EOF

  tags = {
    Name = "${var.project_name}-${var.environment}-api-ec2"
  }

  depends_on = [
    aws_ssm_parameter.api_key,
    aws_cloudwatch_log_group.api_logs
  ]
}