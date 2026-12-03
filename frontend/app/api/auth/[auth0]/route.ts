import { handleAuth } from "@auth0/nextjs-auth0";

// TODO(auth0): once AUTH0_SECRET / AUTH0_BASE_URL / AUTH0_ISSUER_BASE_URL /
// AUTH0_CLIENT_ID / AUTH0_CLIENT_SECRET are set in `.env.local` (see
// `.env.example`), this catch-all route wires up:
//   /api/auth/login    - redirects to Auth0's Universal Login (incl. Google)
//   /api/auth/logout   - clears the session
//   /api/auth/callback - completes the login and sets the session cookie
//   /api/auth/me       - returns the current session's user profile as JSON
// No other code changes are needed to go live.
export const GET = handleAuth();
