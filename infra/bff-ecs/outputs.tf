output "alb_dns_name" {
  description = "DNS name of the ALB"
  value       = aws_lb.bff_alb.dns_name
}

output "alb_listener_http_arn" {
  description = "ARN of the HTTP listener"
  value       = aws_lb_listener.http.arn
}

output "alb_listener_https_arn" {
  description = "ARN of the HTTPS listener (if created)"
  value       = var.acm_cert_arn != null ? aws_lb_listener.https[0].arn : null
}

output "service_name" {
  description = "Name of the ECS service"
  value       = aws_ecs_service.bff.name
}

output "task_definition_family" {
  description = "Family of the ECS task definition"
  value       = aws_ecs_task_definition.bff.family
}

output "bff_service_sg_id" {
  description = "Security group ID for BFF service (for provider ALB rules)"
  value       = aws_security_group.svc_sg.id
}

output "ecr_repository_url" {
  description = "URL of the ECR repository"
  value       = aws_ecr_repository.bff.repository_url
}

output "bff_image" {
  description = "Full BFF image URI with tag"
  value       = "${aws_ecr_repository.bff.repository_url}:${var.image_tag}"
}
