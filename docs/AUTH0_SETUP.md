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
   - Set **Allowed Callback URLs**: `http://localhost:3000/api/auth/callback`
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

# frontend/.env.local
AUTH0_SECRET=<openssl rand -hex 32>
AUTH0_BASE_URL=http://localhost:3000
AUTH0_ISSUER_BASE_URL=https://dev-abc123.us.auth0.com
AUTH0_CLIENT_ID=<from step 2>
AUTH0_CLIENT_SECRET=<from step 2>
```

## 2. Get a real user access token the "real" way (via the app)

Once the env vars above are set and you run `docker compose up` (or
`npm run dev` / `uvicorn ...`):

1. Visit `http://localhost:3000/api/auth/login` → log in via Auth0
   (email/password or Google) → you're redirected back with a session
   cookie.
2. Visit `http://localhost:3000/api/auth/me` → returns your Auth0 profile
   as JSON (confirms login worked).
3. To get the raw **access token** server-side for calling the backend,
   use the SDK's `getAccessToken()` inside a Route Handler, e.g.:

   ```ts
   // app/api/token/route.ts (temporary debug route — remove when done)
   import { getAccessToken } from "@auth0/nextjs-auth0";
   import { NextResponse } from "next/server";

   export async function GET(req: Request) {
     const { accessToken } = await getAccessToken(req as any, NextResponse.next());
     return NextResponse.json({ accessToken });
   }
   ```

   Visit `http://localhost:3000/api/token` after logging in to copy the
   token, then test the backend directly:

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
