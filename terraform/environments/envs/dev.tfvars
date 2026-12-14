environment   = "dev"
frontend_port = 8010
backend_port  = 8011

# Scale-to-zero: dev only runs when explicitly scaled up (see
# .github/workflows/scale-environment.yml), not on every apply.
desired_count = 0

# Flip to "google"/"s3"/"openai" etc. (and set app_secrets_arn) once real
# credentials exist for this environment — every integration stays in
# stub mode by default, same as local dev (see backend/app/config.py).
auth_stub_mode         = true
geocoding_provider     = "stub"
ai_tagging_provider    = "stub"
concierge_llm_provider = "stub"
