environment   = "staging"
frontend_port = 8020
backend_port  = 8021

# Scale-to-zero: staging only runs when explicitly scaled up (see
# .github/workflows/scale-environment.yml), not on every apply.
desired_count = 0

# TODO(auth): staging currently runs with stubbed auth (every request is
# treated as a fake logged-in user, both frontend and backend — see
# frontend/lib/useAuthUser.ts and backend/app/auth.py). This is fine for a
# scale-to-zero preview environment but is NOT the intended long-term
# state. To cut over to real Auth0 for staging:
#   1. Create a dedicated Auth0 "Pizza Tracker (staging)" Application and
#      populate its client secret into the Secrets Manager secret this
#      environment's app_secrets_arn points at (see docs/AUTH0_SETUP.md
#      section 6 for the full per-environment walkthrough).
#   2. Set auth0_domain/auth0_client_id (above `main.tf` module call) and
#      app_secrets_arn for this environment.
#   3. Flip auth_stub_mode to false below.
#   4. Update the matching NEXT_PUBLIC_AUTH_STUB_MODE build-arg for
#      staging in .github/workflows/deploy.yml to "false".
auth_stub_mode         = true
geocoding_provider     = "stub"
ai_tagging_provider    = "stub"
concierge_llm_provider = "stub"
