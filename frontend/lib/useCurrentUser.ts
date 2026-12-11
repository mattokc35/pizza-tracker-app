"use client";

import { useEffect, useState } from "react";
import { useAuthUser as useUser } from "./useAuthUser";
import { getMe, Me, syncProfile } from "./api";

/**
 * Client-side hook exposing the logged-in user's DB record (username,
 * role, etc). Unlike `useUser()` (Auth0 ID token claims only), this is the
 * source of truth for role-gated UI (moderation/admin affordances), since
 * role may come from the DB `users.role` column rather than an Auth0 claim.
 */
export function useCurrentUser(): {
  me: Me | null;
  isLoading: boolean;
} {
  const { user, isLoading: authLoading } = useUser();
  const [me, setMe] = useState<Me | null>(null);
  const [meLoading, setMeLoading] = useState(true);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setMe(null);
      setMeLoading(false);
      return;
    }
    let cancelled = false;
    setMeLoading(true);
    getMe().then((result) => {
      if (cancelled) return;
      setMe(result);
      setMeLoading(false);

      // The access token the backend verifies usually only carries `sub`
      // (no email/name/nickname), so brand new/legacy rows get an ugly
      // sub-derived placeholder username. useUser() has the real ID-token
      // profile client-side; push it to the backend so it can fill in
      // name/username defaults — a no-op once the user has edited either
      // field (see PATCH /me).
      if (result && (user.name || user.nickname || user.email)) {
        Promise.resolve(
          syncProfile({
            name: user.name ?? null,
            nickname: user.nickname ?? null,
            email: user.email ?? null,
          })
        ).catch(() => {
          // Best-effort: a failed sync just leaves the existing
          // name/username in place until the next successful app load.
        });
      }
    });
    return () => {
      cancelled = true;
    };
  }, [authLoading, user]);

  return { me, isLoading: authLoading || meLoading };
}

export function isModerator(me: Me | null): boolean {
  return me?.role === "moderator" || me?.role === "admin";
}

export function isAdmin(me: Me | null): boolean {
  return me?.role === "admin";
}
