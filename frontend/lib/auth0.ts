/**
 * Auth0 Next.js SDK wiring — stubbed until a real Auth0 tenant exists.
 *
 * Once you have an Auth0 tenant + application:
 * 1. Set AUTH0_SECRET, AUTH0_BASE_URL, AUTH0_ISSUER_BASE_URL, AUTH0_CLIENT_ID,
 *    AUTH0_CLIENT_SECRET in `.env.local` (see `.env.example`).
 * 2. Add the SDK's catch-all route handler at
 *    `app/api/auth/[auth0]/route.ts`:
 *
 *      import { handleAuth } from '@auth0/nextjs-auth0';
 *      export const GET = handleAuth();
 *
 *    This wires up /api/auth/login, /api/auth/logout, /api/auth/callback,
 *    and /api/auth/me automatically.
 * 3. Wrap the root layout in `<UserProvider>` from '@auth0/nextjs-auth0/client'
 *    and use `useUser()` / `withPageAuthRequired()` to gate pages.
 * 4. Enable Google as a social connection in the Auth0 dashboard.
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
