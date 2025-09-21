module "cognito_userpool" {
  source = "../../../modules/cognito_userpool"

  name_suffix   = "test"
  domain_prefix = var.domain_prefix
  callback_urls = ["http://localhost:5317/callback"]
  logout_urls   = ["http://localhost:5317/logout"]
}