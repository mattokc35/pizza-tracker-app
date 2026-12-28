environment   = "prod"
frontend_port = 8030
backend_port  = 8031

# Prod runs >= 1 task always-on.
desired_count = 1

# TODO(auth): prod currently runs with stubbed auth (every request is
# treated as a fake logged-in user, both frontend and backend — see
# frontend/lib/useAuthUser.ts and backend/app/auth.py). This means there
# is currently NO real authentication boundary on prod. To cut over to
# real Auth0 for prod:
#   1. Create a dedicated Auth0 "Pizza Tracker (prod)" Application and
#      populate its client secret into the Secrets Manager secret this
#      environment's app_secrets_arn points at (see docs/AUTH0_SETUP.md
#      section 6 for the full per-environment walkthrough).
#   2. Set auth0_domain/auth0_client_id and app_secrets_arn for this
#      environment.
#   3. Flip auth_stub_mode to false below.
#   4. Update the matching NEXT_PUBLIC_AUTH_STUB_MODE build-arg for prod
#      in .github/workflows/deploy.yml to "false".
auth_stub_mode         = true
geocoding_provider     = "stub"
ai_tagging_provider    = "stub"
concierge_llm_provider = "stub"
