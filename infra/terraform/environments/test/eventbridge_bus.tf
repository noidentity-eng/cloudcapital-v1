module "eventbridge_bus" {
  source = "../../modules/eventbridge_bus"

  bus_name = "cloudcapital-test-event-bus"
  # Allowlist any tenant/provider accounts that should be allowed to PutEvents to your bus
  allowed_principal_accounts = [
    "874962954977", # CloudCapital test (this account can PutEvents for testing)
    "941377115419", # slotifyme-prod tenant (example)
    # add more tenant accounts here
  ]

  enable_smoke_rule           = true
  smoke_log_retention_days    = 7
}

output "cloudcapital_test_event_bus_arn" {
  value = module.eventbridge_bus.event_bus_arn
}
