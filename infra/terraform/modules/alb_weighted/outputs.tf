output "alb_dns_name" {
  description = "DNS name of the ALB"
  value       = aws_lb.alb.dns_name
}

output "alb_arn" {
  description = "ARN of the ALB"
  value       = aws_lb.alb.arn
}

output "stable_target_group_arn" {
  description = "ARN of the stable target group"
  value       = aws_lb_target_group.stable.arn
}

output "canary_target_group_arn" {
  description = "ARN of the canary target group"
  value       = aws_lb_target_group.canary.arn
}

output "security_group_id" {
  description = "ID of the ALB security group"
  value       = aws_security_group.alb_sg.id
}














