/**
 * Auth0 Next.js SDK (v4) client — server-side session management.
 *
 * `middleware.ts` mounts the auth routes automatically:
 *   /auth/login    - redirects to Auth0's Universal Login (incl. Google)
 *   /auth/logout   - clears the session
 *   /auth/callback - completes the login and sets the session cookie
 *   /auth/profile  - returns the current session's user profile as JSON
 *   /auth/access-token - returns the access token
 *
 * Setup checklist to go fully live:
 * 1. Create an Auth0 tenant + Regular Web Application + API (see
 *    docs/AUTH0_SETUP.md). [done]
 * 2. Set AUTH0_SECRET, APP_BASE_URL, AUTH0_DOMAIN, AUTH0_CLIENT_ID,
 *    AUTH0_CLIENT_SECRET, AUTH0_AUDIENCE in `.env.local` (see
 *    `.env.example`). [done]
 * 3. Enable Google as a social connection in the Auth0 dashboard and assign
 *    it to the application. [optional, not yet confirmed]
 * 4. Attach the user's access token (`auth0.getAccessToken()`) as an
 *    `Authorization: Bearer` header on backend requests in `lib/api.ts`
 *    [still TODO], and flip `AUTH_STUB_MODE=false` in `backend/.env` once
 *    verified end-to-end (see `backend/app/auth.py`).
 */
import { Auth0Client } from "@auth0/nextjs-auth0/server";

export const auth0 = new Auth0Client({
  authorizationParameters: {
    audience: process.env.AUTH0_AUDIENCE,
  },
});
