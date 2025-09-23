output "alb_dns_name" { value = aws_lb.alb.dns_name }
output "repo_url"     { value = aws_ecr_repository.repo.repository_url }
output "provider_stable_target_group_arn" { value = aws_lb_target_group.provider_stable.arn }
output "provider_canary_target_group_arn" { value = aws_lb_target_group.provider_canary.arn }
output "alb_security_group_id" { value = aws_security_group.alb_sg.id }