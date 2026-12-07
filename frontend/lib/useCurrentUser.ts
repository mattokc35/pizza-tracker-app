"use client";

import { useEffect, useState } from "react";
import { useUser } from "@auth0/nextjs-auth0/client";
import { getMe, Me } from "./api";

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
      if (!cancelled) {
        setMe(result);
        setMeLoading(false);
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
