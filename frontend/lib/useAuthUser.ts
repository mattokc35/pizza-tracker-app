"use client";

import { useUser as useAuth0User } from "@auth0/nextjs-auth0/client";

// Mirrors the backend's AUTH_STUB_MODE (see app/auth.py): the backend
// already answers every request as a single stub user regardless of the
// `Authorization` header, so logged-in-only UI (preferences, account
// deletion/export) can't be exercised locally/in CI/E2E without a real
// Auth0 tenant unless the frontend also has a way to simulate a session.
//
// Only active when NEXT_PUBLIC_AUTH_STUB_MODE="true" is explicitly set
// (docker-compose's frontend service sets this for local dev/E2E) — left
// unset, this always defers to the real `useUser()` hook, so normal/prod
// behavior (and existing tests that mock `@auth0/nextjs-auth0/client`)
// is unaffected.
const STUB_USER = {
  name: "Stub User",
  nickname: "stub_user",
  email: "stub.user@example.com",
  sub: "auth0|stub-user-0001",
};

export function useAuthUser(): {
  user?: { name?: string | null; nickname?: string | null; email?: string | null };
  isLoading: boolean;
  error?: Error;
} {
  const auth0 = useAuth0User();
  if (process.env.NEXT_PUBLIC_AUTH_STUB_MODE === "true") {
    return { user: STUB_USER, isLoading: false };
  }
  // auth0-nextjs's `useUser()` types `user`/`error` as `| null`, not
  // `| undefined`; normalize so both branches share one return shape.
  return {
    user: auth0.user ?? undefined,
    isLoading: auth0.isLoading,
    error: auth0.error ?? undefined,
  };
}
