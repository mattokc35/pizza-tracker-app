# 🍕 Pizza Tracker

A full-stack app for finding, rating, and tracking the best pizza slices around
you — built as an end-to-end showcase of a modern web stack: a Next.js/MUI
frontend, a FastAPI backend, background job processing, AI-assisted features,
and real AWS infrastructure provisioned entirely with Terraform.

> Built iteratively across ten phases (0–9): core CRUD → geocoding & map →
> ratings → social/profile → photo uploads → recommendations → an AI
> concierge chatbot → privacy & hardening/E2E testing → production AWS infra
> → a Google Places-powered data backfill for the NYC/Jersey City/Hoboken
> metro area.

<!-- Add a screenshot or short GIF of the map view / pizzeria detail page here -->

## What it does

- **Discover** pizzerias near you on an interactive map (geolocation +
  geocoded addresses), or browse the full list.
- **Rate** individual slices across a detailed set of 0–10 criteria (crust,
  sauce, cheese, value, etc.), with optional photo uploads.
- **Get recommendations** tailored to your rating history and preferences.
- **Ask the AI concierge** natural-language questions like "where's the best
  thin-crust near me?" — backed by an LLM with tool-calling access to the
  app's own data.
- **Build a profile** of the pizzerias/slices you've rated, and follow the
  social layer.
- **Moderate** flagged ratings and photos (role-gated moderator queue).

## Architecture at a glance

```mermaid
flowchart LR
    subgraph Client
      FE["Next.js 14 Frontend<br/>(MUI, Tailwind, Google Maps)"]
    end

    subgraph AWS
      CF["CloudFront"]
      ALB["ALB"]
      subgraph ECS["ECS Fargate"]
        API["FastAPI backend"]
        Worker["Celery worker"]
        Beat["Celery beat"]
      end
      RDS[("RDS PostgreSQL")]
      Redis[("ElastiCache / Redis")]
      S3[("S3 photo storage")]
    end

    Auth0["Auth0"]
    LLM["LLM provider"]
    Places["Google Places API"]

    FE -- HTTPS --> CF --> ALB --> API
    FE -. OIDC .- Auth0
    API --> RDS
    API --> Redis
    API --> S3
    API --> LLM
    Worker --> Redis
    Worker --> RDS
    Worker --> S3
    Beat --> Worker
    Worker -. backfill .- Places
```

## Frontend

- **Framework**: [Next.js 14](https://nextjs.org/) (App Router), TypeScript.
- **UI**: [Material UI (MUI) v9](https://mui.com/) component library with a
  custom theme (light/dark mode, toggle in the header), composed with
  Tailwind CSS utility classes for layout/spacing where MUI's `sx` prop isn't
  a better fit. [Inter](https://fonts.google.com/specimen/Inter) for
  typography.
- **Maps**: [`@vis.gl/react-google-maps`](https://github.com/visgl/react-google-maps)
  + `@googlemaps/markerclusterer` for the interactive pizzeria map, with a
  geolocation-based "Near me" search.
- **Auth**: [`@auth0/nextjs-auth0`](https://github.com/auth0/nextjs-auth0) on
  the client/edge; ships with an `AUTH_STUB_MODE` so the whole app runs
  locally without a real Auth0 tenant configured (see
  [`docs/AUTH0_SETUP.md`](docs/AUTH0_SETUP.md) to go live).
- **Observability**: [`@sentry/nextjs`](https://www.npmjs.com/package/@sentry/nextjs)
  (no-op unless `SENTRY_DSN` is set).
- **Testing**: [Jest](https://jestjs.io/) + [Testing
  Library](https://testing-library.com/) for component tests,
  [Playwright](https://playwright.dev/) for end-to-end tests.

## Backend

- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Python 3.12),
  structured around `app/routers/*` per domain:

  | Router | Responsibility |
  |---|---|
  | `pizzerias` | CRUD + search for pizzerias |
  | `slices` | Pizza slice/style entries per pizzeria |
  | `ratings` | Submitting and listing ratings, flagging |
  | `photos` | Photo upload, moderation, dev storage endpoints |
  | `moderation` | Moderator queue for flagged ratings/photos |
  | `recommendations` | Personalized recommendation feed |
  | `concierge` | AI chatbot endpoint |
  | `users` / `me` | Profile, preferences, current-user info |

- **Auth**: Auth0 JWT verification (`app/auth.py`), with the same
  stub-until-configured pattern as the frontend (`AUTH_STUB_MODE`) so the API
  is fully runnable without a real tenant; role-based access control for
  moderator-only endpoints.
- **AI concierge**: `app/concierge/` — an LLM-backed chat service
  (`service.py`) with structured tool-calling (`tools.py`) against the app's
  own pizzeria/rating data, plus `app/llm.py` for the provider client and
  `app/ai_tagging.py` for automatic photo tagging.
- **Recommendations**: `app/recommendations.py` scores pizzerias/slices
  against a user's rating history and stated preferences.
- **Geocoding**: `app/geocoding.py` is a pluggable client — a deterministic
  fake geocoder for local dev/CI, or the real Google Maps Geocoding API when
  `GEOCODING_PROVIDER=google` is configured.
- **Places backfill**: `app/places_import/` drives a one-time/rerunnable
  import of real pizzerias from the Google Places API for the NYC/Jersey
  City/Hoboken metro area (grid search + cost controls), upserted against
  existing data by `(source, external_id)` — see
  [`docs/PLACES_IMPORT.md`](docs/PLACES_IMPORT.md).
- **Storage & images**: `app/storage.py` (S3-backed photo storage) and
  `app/image_processing.py` (EXIF stripping before anything is persisted).
- **Observability**: `app/observability.py` wraps Sentry (error tracking,
  no-op unless `SENTRY_DSN` is set) for both the API and Celery workers.

## Database

- **PostgreSQL** via SQLAlchemy 2.0 models (`app/models.py`) and **Alembic**
  migrations (`backend/alembic/versions/`).
- Pizzerias store plain `lat`/`lng` columns (with room to move to PostGIS
  geometry later); imported pizzerias carry `source`/`external_id` provenance
  columns so re-running the Places backfill can detect and skip duplicates.
- Core entities: pizzerias, slices (pizza styles per pizzeria), ratings
  (multi-criteria, 0–10 scale), photos, users/profiles, flags.

## Auth

- **[Auth0](https://auth0.com/)** for authentication on both the frontend and
  backend, via JWT verification against a namespaced custom claim for roles.
- Ships in **stub mode** by default (`AUTH_STUB_MODE=true`) so the entire
  stack — frontend, API, local dev, and CI — runs without needing a real
  Auth0 tenant. Flip `AUTH_STUB_MODE=false` and set `AUTH0_DOMAIN`/
  `AUTH0_AUDIENCE`/etc. to go live; see
  [`docs/AUTH0_SETUP.md`](docs/AUTH0_SETUP.md).
- Simple **role-based access control** (regular user vs. moderator) gates the
  moderation queue and flagging-review endpoints.

## Background jobs

- **[Celery](https://docs.celeryq.dev/)** + **Redis** as the broker/result
  backend, with separate `worker` and `beat` services (see
  `docker-compose.yml`).
- Jobs include: async photo processing (EXIF stripping, thumbnailing) after
  upload, AI-based photo/content tagging, and the Google Places backfill
  import.

## Storage

- Photos are stored in **AWS S3**, served through **CloudFront** in
  production (`app/storage.py`, `terraform/modules/s3_cloudfront`).
- Local dev uses a filesystem-backed stand-in storage path (`dev_storage`
  endpoints in `app/routers/photos.py`) so nothing requires real AWS
  credentials to develop against.

## CI/CD

GitHub Actions workflows in [`.github/workflows/`](.github/workflows):

| Workflow | Trigger | What it does |
|---|---|---|
| `ci.yml` | every push/PR | Backend: `ruff` lint + `pytest`. Frontend: lint, Jest tests, `next build`. Then an `e2e` job runs Playwright against the built app. |
| `deploy.yml` | push to `master` (dev/staging) or manual dispatch (prod) | Builds & pushes Docker images to ECR, updates the ECS task definition/service per environment |
| `terraform-plan.yml` | PRs touching `terraform/` | Posts a `terraform plan` for review |
| `terraform-apply.yml` | merge to `master` / manual dispatch | Applies Terraform per environment |
| `scale-environment.yml` | PR open/close, manual | Scales the `dev` ECS service to/from zero so PR preview environments don't idle-cost money |

- **Auth**: deploys authenticate to AWS purely via **GitHub OIDC** — no
  long-lived AWS access keys stored anywhere (`terraform/modules/oidc_iam`,
  [`docs/AWS_OIDC_BOOTSTRAP.md`](docs/AWS_OIDC_BOOTSTRAP.md)).
- **Environments**: `dev` auto-deploys on every push/PR for live previews;
  `staging` deploys on merge to `master` behind a protected GitHub
  Environment; `prod` **never** deploys automatically — only via manual
  `workflow_dispatch`, also gated behind a protected Environment requiring
  reviewer approval.

## Infrastructure

Entirely defined in [`terraform/`](terraform):

- `terraform/global` — account-wide resources (ECR, shared IAM).
- `terraform/bootstrap` — one-time bootstrap (remote state backend, OIDC
  provider).
- `terraform/environments` — per-environment stack (`envs/dev.tfvars`,
  `staging.tfvars`, `prod.tfvars`), composing the modules below.
- `terraform/modules/` — `network` (VPC/subnets), `ecs_cluster` /
  `ecs_service` (**ECS Fargate**), `alb`, `rds` (PostgreSQL), `s3_cloudfront`
  (photo storage/CDN), `cloudfront_app` (frontend CDN), `ecr`, `oidc_iam`.
- Each environment can scale its ECS service's `desired_count` to `0` to
  avoid paying for idle compute (used heavily for `dev` PR previews).

## Local development

Spin up the whole stack with Docker Compose:

```bash
docker compose up --build
```

This runs: `db` (PostgreSQL), `redis`, `backend` (FastAPI, hot-reload),
`worker` + `beat` (Celery), and `frontend` (Next.js, hot-reload). Everything
works out of the box with stubbed Auth0, geocoding, and local photo storage —
no external API keys required for core functionality.

Running the frontend or backend outside Docker:

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Testing

- **Backend**: `pytest` (`backend/tests/`), linted with `ruff`.
- **Frontend**: `npm test` — Jest + Testing Library component tests for
  pages and components (ratings, concierge widget, near-me, nav, etc.).
- **End-to-end**: Playwright (`frontend/e2e` via `npx playwright test`),
  run against a built app in CI's `e2e` job.
- **Security**: dependency/vulnerability scanning and privacy/hardening pass
  completed in Phase 7 (see [`docs/DATA_RETENTION.md`](docs/DATA_RETENTION.md)
  for the data-retention policy that came out of it).

## Tech stack summary

| Layer | Technology |
|---|---|
| Frontend framework | Next.js 14 (App Router), TypeScript |
| UI library | Material UI (MUI) v9, Tailwind CSS |
| Maps | Google Maps JS API via `@vis.gl/react-google-maps` |
| Backend framework | FastAPI (Python 3.12) |
| Database | PostgreSQL + SQLAlchemy 2.0 + Alembic |
| Auth | Auth0 (JWT, stub mode for local/dev) |
| Background jobs | Celery + Redis |
| AI | LLM-backed concierge chatbot with tool-calling; AI photo tagging |
| Object storage | AWS S3 + CloudFront |
| Infra as code | Terraform (ECS Fargate, RDS, ALB, CloudFront, VPC, OIDC) |
| CI/CD | GitHub Actions, GitHub OIDC → AWS (no static credentials) |
| Containers | Docker / Docker Compose |
| Testing | Pytest, Jest, Testing Library, Playwright |
| Observability | Sentry |
