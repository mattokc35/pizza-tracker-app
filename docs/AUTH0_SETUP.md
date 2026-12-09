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
