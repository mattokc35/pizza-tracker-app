/**
 * Auth0 Next.js SDK wiring — stubbed until a real Auth0 tenant exists.
 *
 * The SDK's catch-all route handler (`app/api/auth/[auth0]/route.ts`) and
 * `<UserProvider>` (wrapping the root layout) are already wired in, so
 * going live only requires:
 * 1. Create an Auth0 tenant + application + API (see README for steps).
 * 2. Set AUTH0_SECRET, AUTH0_BASE_URL, AUTH0_ISSUER_BASE_URL, AUTH0_CLIENT_ID,
 *    AUTH0_CLIENT_SECRET in `.env.local` (see `.env.example`).
 * 3. Enable Google as a social connection in the Auth0 dashboard and assign
 *    it to the application.
 * 4. Use `useUser()` (see `components/NavAuth.tsx`) or
 *    `withPageAuthRequired()` to gate pages that require login, and pass the
 *    session's access token as an `Authorization: Bearer` header in
 *    `lib/api.ts` so the backend can verify it (see `backend/app/auth.py`).
 *
 * Until then, `getSessionUser` below returns a mock session so pages can be
 * built/tested against the final shape without a live tenant.
 */
export interface SessionUser {
  sub: string;
  email: string;
  name: string;
}

const STUB_SESSION_USER: SessionUser = {
  sub: "auth0|stub-user-0001",
  email: "stub.user@example.com",
  name: "Stub User",
};

// TODO(auth0): replace with `getSession()` from '@auth0/nextjs-auth0' once
// real credentials are configured.
export async function getSessionUser(): Promise<SessionUser | null> {
  return STUB_SESSION_USER;
}
