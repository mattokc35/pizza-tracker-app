environment   = "staging"
frontend_port = 8020
backend_port  = 8021

# Scale-to-zero: staging only runs when explicitly scaled up (see
# .github/workflows/scale-environment.yml), not on every apply.
desired_count = 0

auth_stub_mode         = true
geocoding_provider     = "stub"
ai_tagging_provider    = "stub"
concierge_llm_provider = "stub"
