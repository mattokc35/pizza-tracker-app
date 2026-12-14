environment   = "prod"
frontend_port = 8030
backend_port  = 8031

# Prod runs >= 1 task always-on.
desired_count = 1

# Flip these once the real Auth0 "prod" Application + other real
# credentials exist and app_secrets_arn points at the populated secret
# (see docs/AUTH0_SETUP.md's per-environment section).
auth_stub_mode         = true
geocoding_provider     = "stub"
ai_tagging_provider    = "stub"
concierge_llm_provider = "stub"
