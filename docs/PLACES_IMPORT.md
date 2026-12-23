# Phase 9: Google Places backfill (one-time import)

This is a **one-time job**, not a recurring sync: the map starts empty, and
this script imports real pizzerias across NYC + Jersey City + Hoboken from
the Google Places API (New), then exits. See
`backend/app/places_import/` (grid/client/cost modules) and
`backend/scripts/import_places_backfill.py` (the orchestration script)
for the implementation.

## 1. Get a Google Places API (New) key

1. In the Google Cloud Console, create (or pick) a project, then enable
   **Places API (New)** (Billing must be enabled on the project — this
   job's real spend is expected to land in the $0-20 range, see the
   budget note below).
2. **APIs & Services → Credentials → Create Credentials → API key.**
   Restrict it (API restrictions → Places API (New) only) so a leaked key
   can't be used for other Google Cloud billing.
3. This key is **only** used by this one-time import script — it is not
   needed by the running app, and there is no stub/dev fallback for it
   (see `backend/app/places_import/client.py`'s docstring). Don't put it
   in `backend/.env` unless you're actually running the import locally.

## 2. Budget / free-tier risk note

Approved budget for this one-time job: **$0-20** (absolute, non-overridable
backstop in the script: $50 — see `backend/app/places_import/cost.py`).
Google's Places API (New) free tier (at implementation time; re-verify at
https://developers.google.com/maps/billing-and-pricing/pricing before
running this again) is:

| SKU | Free calls/month | Price above cap |
| --- | --- | --- |
| Nearby Search Pro | 5,000 | $32 / 1,000 |
| Place Details Pro | 5,000 | $17 / 1,000 |
| Place Photos | 1,000 | $7 / 1,000 |

**These caps are account-wide per calendar month, not scoped to this
job.** If anything else on the same GCP project/billing account already
used part of a cap this month, this job eats into what's left rather than
getting its own fresh 5,000/1,000 allotment. Run `--dry-run` (the
default) first and check the projected cost; if you're unsure how much of
the free tier is already consumed this month, check the Cloud Console's
Billing → Reports page before running `--execute`.

## 3. Configuring the key per environment

The key is stored in each environment's shared app-secrets entry in AWS
Secrets Manager (the same secret `auth0_client_secret`/`google_maps_api_key`/
`openai_api_key`/`sentry_dsn` already live in — see `app_secrets_arn` in
`terraform/environments/variables.tf`), under the JSON key
`google_places_api_key`:

```bash
aws secretsmanager get-secret-value \
  --secret-id <app_secrets_arn for this environment> \
  --query SecretString --output text | python3 -m json.tool
# merge the existing JSON with {"google_places_api_key": "<your key>"}, then:
aws secretsmanager put-secret-value \
  --secret-id <app_secrets_arn for this environment> \
  --secret-string '<merged JSON>'
```

The backend ECS task definition already reads this key as
`GOOGLE_PLACES_API_KEY` whenever `app_secrets_arn` is set for that
environment (see `terraform/modules/ecs_service/main.tf`); no Terraform
apply is needed beyond what's already merged for Phase 9 — only the
Secrets Manager value itself needs to be populated per environment before
running the import there.

For a **local** run, set it in `backend/.env` instead:

```
GOOGLE_PLACES_API_KEY=<your key>
```

## 4. Running the import

Always dry-run first (the default — no network calls, no DB writes, just
the grid size + projected cost):

```bash
cd backend
python -m scripts.import_places_backfill
```

Once the projected cost looks right, actually run it:

```bash
python -m scripts.import_places_backfill --execute
```

Useful flags (see `python -m scripts.import_places_backfill --help`):

- `--max-cost-usd` (default 20): soft ceiling; refuses to `--execute` past
  this unless `--force` is also given. The $50 absolute ceiling can never
  be overridden by `--force`.
- `--force`: proceed past `--max-cost-usd` anyway (still capped at $50).
- `--radius-meters` / `--step-meters` (defaults 700 / 1000): grid tuning —
  see `backend/app/places_import/grid.py`'s docstring for why overlap
  matters (Nearby Search's 20-result-per-call cap with no pagination).
- `--estimated-unique-places`: override the real-world pizzeria-count
  assumption the cost estimate's Details/Photos projection is based on
  (default 2,500 — see `backend/app/places_import/cost.py`).
- `--no-photos`: skip the Place Photos fetch (saves that SKU's cost;
  pizzerias still get name/address/lat-lng/rating).

The script is **idempotent**: a pizzeria already imported (keyed on
`(source="google_places", external_id=<Google Place ID>)`, enforced by a
DB unique constraint) is skipped, not duplicated or overwritten, on any
re-run.

## 5. Running it as a one-off ECS task (not via Terraform)

Unlike `db-init` (see `terraform/modules/rds/main.tf`), this job is not
wired into `terraform apply` — it's a manual, one-time operator action,
not something that should re-run on every `apply`. Run it as a one-off
task on the existing backend task definition instead (it already has
`DATABASE_URL`, `GOOGLE_PLACES_API_KEY`, and `STORAGE_PROVIDER=s3`/photo
bucket env wired in — see step 3 above):

```bash
aws ecs run-task \
  --region <aws_region> \
  --cluster <ecs_cluster_arn> \
  --task-definition <project>-<environment>-backend \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[<public_subnet_ids>],securityGroups=[<fargate_tasks_security_group_id>],assignPublicIp=ENABLED}" \
  --overrides '{"containerOverrides":[{"name":"backend","command":["python","-m","scripts.import_places_backfill","--execute"]}]}'
```

Then tail CloudWatch Logs (`/ecs/<project>-<environment>-backend`) for the
end-of-run summary (counts inserted/skipped/failed + estimated spend).

## 6. After the import

Spot-checking a sample of imported entries against Google Maps for
sanity (right name/address/location) is a manual step for the operator —
not automated by this job.
