output "stable_service_name"  { value = aws_ecs_service.stable.name }
output "canary_service_name"  { value = aws_ecs_service.canary.name }
output "ecr_repo_url"         { value = aws_ecr_repository.repo.repository_url }