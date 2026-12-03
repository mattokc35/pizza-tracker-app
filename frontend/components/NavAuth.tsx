"use client";

import { useUser } from "@auth0/nextjs-auth0/client";

/**
 * Shows login/logout links once a real Auth0 tenant is wired up (see
 * `lib/auth0.ts`). Until then `useUser()` simply reports no session, so
 * this renders the "Log in" link — it's a correct, inert drop-in.
 */
export function NavAuth() {
  const { user, isLoading } = useUser();

  if (isLoading) {
    return null;
  }

  if (user) {
    return (
      <a
        href="/api/auth/logout"
        className="ml-auto text-sm text-blue-600 hover:underline"
      >
        Log out ({user.email ?? user.name})
      </a>
    );
  }

  return (
    <a href="/api/auth/login" className="ml-auto text-sm text-blue-600 hover:underline">
      Log in
    </a>
  );
}
