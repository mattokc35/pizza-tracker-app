# Getting an Auth0 Token for Pizza Tracker

This covers both (a) getting your Auth0 app credentials, and (b) getting an
actual access token (JWT) to test against the FastAPI backend directly
(e.g. with `curl`).

## 1. Get your tenant credentials

1. Sign up at https://auth0.com/signup (you need to do this yourself — I
   can't create a third-party account on your behalf).
2. **Applications → Applications → Create Application** → "Regular Web
   Application" → pick **Next.js** as the framework (or just "Other").
   - Note the **Domain** (e.g. `dev-abc123.us.auth0.com`), **Client ID**,
     and **Client Secret** on the app's "Settings" tab.
   - Set **Allowed Callback URLs**: `http://localhost:3000/auth/callback`
   - Set **Allowed Logout URLs**: `http://localhost:3000`
3. **Applications → APIs → Create API**:
   - Name: `Pizza Tracker API`
   - Identifier (this is your `AUTH0_AUDIENCE`): `https://pizza-tracker-api`
   - Signing Algorithm: `RS256`
4. **Authentication → Social → Google** → enable it, then on the
   Application's "Connections" tab make sure Google is toggled on for your
   app.

Put these into your env files:

```
# backend/.env
AUTH0_DOMAIN=dev-abc123.us.auth0.com
AUTH0_AUDIENCE=https://pizza-tracker-api
AUTH_STUB_MODE=false

# frontend/.env.local (Auth0 Next.js SDK v4)
APP_BASE_URL=http://localhost:3000
AUTH0_DOMAIN=dev-abc123.us.auth0.com
AUTH0_CLIENT_ID=<from step 2>
AUTH0_CLIENT_SECRET=<from step 2>
AUTH0_SECRET=<openssl rand -hex 32>
```

## 2. Get a real user access token the "real" way (via the app)

Once the env vars above are set and you run `docker compose up` (or
`npm run dev` / `uvicorn ...`):

1. Visit `http://localhost:3000/auth/login` → log in via Auth0
   (email/password or Google) → you're redirected back with a session
   cookie.
2. Visit `http://localhost:3000/auth/profile` → returns your Auth0 profile
   as JSON (confirms login worked).
3. To get the raw **access token** for calling the backend directly,
   visit `http://localhost:3000/auth/access-token` after logging in — the
   v4 SDK's middleware (`frontend/middleware.ts`) mounts this route
   automatically; it returns the token as JSON. Then test the backend
   directly:

   ```bash
   curl -H "Authorization: Bearer <accessToken>" http://localhost:8000/me
   ```

## 3. Get a token quickly without the frontend (client_credentials, for API-only smoke tests)

On the API's page in the Auth0 dashboard: **Applications → APIs →
Pizza Tracker API → Test tab**. Auth0 generates a ready-to-run `curl`
command that does a `client_credentials` grant and prints an access token
for that audience. This is the fastest way to get *a* valid JWT to hit
`GET /me` or other endpoints without going through a browser login — note
it represents a machine-to-machine client, not a real end user, so
`sub`/`email` claims will look different from a real user login.

```bash
curl --request POST \
  --url https://dev-abc123.us.auth0.com/oauth/token \
  --header 'content-type: application/json' \
  --data '{
    "client_id":"<M2M app client id, from the Test tab>",
    "client_secret":"<M2M app client secret>",
    "audience":"https://pizza-tracker-api",
    "grant_type":"client_credentials"
  }'
```

Then:

```bash
curl -H "Authorization: Bearer <token from above>" http://localhost:8000/me
```

With `AUTH_STUB_MODE=false`, the backend will verify this token's
signature/issuer/audience via JWKS (see `backend/app/auth.py`) instead of
returning the mock user.

## 4. Role-based access control (RBAC) via a custom claim

Phase 3 adds `Regular User` / `Moderator` / `Admin` roles. The backend
uses a **hybrid** source of truth (`backend/app/auth.py`,
`_resolve_effective_role`):

1. If the verified JWT carries the namespaced custom claim
   `https://pizza-tracker/roles` (a string or array of strings matching
   `user` / `moderator` / `admin`), that value wins.
2. Otherwise it falls back to the `users.role` column in Postgres.

This means RBAC is fully functional today via the DB column (see
`backend/scripts/seed_admin.py` to bootstrap the first admin, or the
admin-only `PATCH /users/{id}/role` endpoint), with no live Auth0 tenant
required. Once a real tenant is configured, wiring up the claim lets Auth0
itself be the role source of truth instead:

1. **Auth0 Dashboard → Actions → Library → Build Custom** (Post-Login
   trigger):

   ```js
   exports.onExecutePostLogin = async (event, api) => {
     const roles = (event.authorization && event.authorization.roles) || [];
     api.accessToken.setCustomClaim("https://pizza-tracker/roles", roles);
   };
   ```

2. **User Management → Roles**: create `user`, `moderator`, `admin` roles
   (names must match `backend/app/models.py`'s `UserRole` enum values
   exactly) and assign them to users under **User Management → Users →
   [user] → Roles**.
3. Attach the Action to the **Post-Login** flow under **Actions → Flows**.
4. Confirm it works by decoding a fresh access token (e.g. at
   https://jwt.io) and checking for the `https://pizza-tracker/roles`
   claim, then calling a moderator-gated endpoint
   (e.g. `DELETE /pizzerias/{id}`) with that token.

Note the claim takes precedence over the DB column but never writes back
to it — promoting/demoting via Auth0 roles does not change `users.role`,
so keep both in sync manually if you rely on the claim as the primary
source of truth.

## 5. Display name/username (no Auth0 tenant changes needed)

The backend's access-token verification (`backend/app/auth.py`) typically
only sees the `sub` claim — not `email`/`name`/`nickname`, which live on
the **ID token** instead. So `get_or_create_current_user` initially
creates each user with a placeholder username/email derived from `sub`.

Rather than adding another Auth0 Action/custom claim, the frontend fixes
this up directly: Next.js's Auth0 SDK session already has the ID token's
`name`/`nickname`/`email` (via `useUser()`). `lib/useCurrentUser.ts` posts
these to `POST /me/sync-profile` on every app load, which fills in
`users.name`/`users.username` — but only for fields the user hasn't
already edited themselves via `PATCH /me` (see `users.name_edited` /
`users.username_edited`). This also self-heals any pre-existing users
created before this feature shipped, the next time they log in.

## 6. Production setup (Phase 8 — dev/staging/prod environments)

Everything above describes a single local dev tenant/app. Production
infrastructure (see `terraform/`) runs 3 isolated environments, each with
its own ECS-hosted frontend behind its own CloudFront distribution and no
custom domain yet (just the default `*.cloudfront.net` certificate/URL —
see `terraform/modules/cloudfront_app`). Each environment needs its own
Auth0 **Application** so callback/logout URLs and client secrets stay
isolated per environment (a staging bug or compromised secret can't affect
prod's auth).

This part — creating the paid-tier tenant and the 3 Applications — can
only be done by you in the Auth0 dashboard; it can't be scripted or done
on your behalf.

### 6.1. One-time tenant setup

1. Upgrade/create your Auth0 tenant to a paid tier that allows multiple
   production-grade Applications and (if you want RBAC via claims, see
   section 4) the Actions feature — both work on the free tier too, but a
   paid tier removes the monthly active user cap once this is live for
   real users.
2. Re-create the **API** from step 1 above once, tenant-wide (APIs are not
   per-application) — reuse the same `https://pizza-tracker-api` audience
   across dev/staging/prod unless you specifically want isolated token
   audiences per environment (not necessary here; the backend's
   `AUTH0_AUDIENCE` env var is set per-environment either way, so you
   *can* use different audiences if you prefer — just make sure each
   environment's ECS task env var matches whatever audience you chose for
   its Application).

### 6.2. Per-environment Application (repeat 3x: dev, staging, prod)

1. **Applications → Applications → Create Application** → "Regular Web
   Application" → name it clearly, e.g. `Pizza Tracker (staging)`.
2. Find that environment's frontend CloudFront domain:
   ```bash
   cd terraform/environments
   terraform output -raw frontend_url   # e.g. https://d1234abcd5678.cloudfront.net
   ```
   This is `https://` + the `frontend_domain_name` output of
   `terraform/modules/cloudfront_app`, read via that state's `frontend_url`
   output (re-init with `-backend-config="key=env/staging/terraform.tfstate"`, etc., to read a different environment's state).
3. On the Application's **Settings** tab, set (substituting that
   environment's real CloudFront domain):
   - **Allowed Callback URLs**: `https://<frontend-cloudfront-domain>/auth/callback`
   - **Allowed Logout URLs**: `https://<frontend-cloudfront-domain>`
   - **Allowed Web Origins**: `https://<frontend-cloudfront-domain>`
   - Leave `http://localhost:3000/...` entries out of these — dev/staging/
     prod Applications are only reached via their CloudFront URL, never
     localhost. Keep a 4th, separate Application (your existing local-dev
     one from section 1) for localhost work.
4. Note the **Domain**, **Client ID**, and **Client Secret** — these feed
   the corresponding environment's `terraform/environments/envs/<env>.tfvars`
   / the RDS-stored app secrets (`auth0_client_secret`) consumed by the
   `ecs_service` module (see `app_secrets_arn` in
   `terraform/modules/ecs_service/main.tf`); do **not** put the client
   secret directly in a `.tfvars` file (those are checked into git) — it
   belongs in the Secrets Manager secret the environment's stack already
   wires up, added out-of-band via the AWS console/CLI, same as the
   session secret.
5. On the Application's **Connections** tab, enable the same Google
   connection as your dev tenant (or none, if you want
   password/email-only for non-dev environments initially).
6. Repeat for the other 2 environments with their own CloudFront domains.

### 6.3. Updating callback URLs after a redeploy

A CloudFront distribution's domain name is stable for the distribution's
lifetime — it only changes if the distribution itself is destroyed and
recreated (not a normal `terraform apply`/image deploy). If that ever
happens, update that environment's Application's callback/logout/origin
URLs to match the new domain before anyone can log in again.

### 6.4. Custom domain (future)

Once a real domain is purchased and pointed at CloudFront (not yet done —
see the Phase 8 scope notes), replace the `*.cloudfront.net` URLs above
with the real per-environment hostnames (e.g. `app.example.com`,
`staging.example.com`) in each Application's settings, and update
`APP_BASE_URL`/`AUTH0_DOMAIN` env vars accordingly. No Terraform changes
are required purely for this — it only touches Auth0 dashboard config and
(separately) ACM/Route 53/CloudFront aliases, which are out of scope for
this phase.
