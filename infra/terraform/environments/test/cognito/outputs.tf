output "user_pool_id" {
  description = "ID of the Cognito User Pool"
  value       = module.cognito_userpool.user_pool_id
}

output "user_pool_client_id" {
  description = "ID of the Cognito User Pool Client"
  value       = module.cognito_userpool.user_pool_client_id
}

output "hosted_domain" {
  description = "Hosted domain for Cognito"
  value       = module.cognito_userpool.hosted_domain
}

output "issuer" {
  description = "Issuer URL for JWT validation"
  value       = module.cognito_userpool.issuer
}

output "authorize_url" {
  description = "Hosted UI authorize URL"
  value       = module.cognito_userpool.authorize_url
}