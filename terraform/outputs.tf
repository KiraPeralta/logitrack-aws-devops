output "ec2_public_ip" {
  description = "IP pública asignada a la instancia de LogiTrack"
  value       = aws_instance.api_server.public_ip
}

output "api_swagger_url" {
  description = "URL de documentación interactiva Swagger UI"
  value       = "http://${aws_instance.api_server.public_ip}/docs"
}

output "api_health_url" {
  description = "Endpoint de verificación de salud"
  value       = "http://${aws_instance.api_server.public_ip}/health"
}

output "cloudwatch_log_group" {
  description = "Nombre del Log Group en Amazon CloudWatch"
  value       = aws_cloudwatch_log_group.api_logs.name
}

output "ssm_parameter_path" {
  description = "Ruta del secreto cifrado en SSM Parameter Store"
  value       = aws_ssm_parameter.api_key.name
}