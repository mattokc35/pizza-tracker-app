"use client";

import { useAuthUser as useUser } from "@/lib/useAuthUser";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";

/**
 * Shows login/logout links once a real Auth0 tenant is wired up (see
 * `lib/auth0.ts`). Until then `useUser()` simply reports no session, so
 * this renders the "Log in" link — it's a correct, inert drop-in.
 *
 * Also shows a link to the current user's own profile, and (when their
 * effective role is moderator/admin) a link to the moderation queue.
 */
export function NavAuth() {
  const { user, isLoading } = useUser();
  const { me } = useCurrentUser();

  if (isLoading) {
    return null;
  }

  if (user) {
    return (
      <div className="ml-auto flex items-center gap-4">
        {me && (
          <a
            href={`/profile/${encodeURIComponent(me.username)}`}
            className="text-sm text-blue-600 hover:underline"
          >
            My profile
          </a>
        )}
        {me && (
          <a href="/for-you" className="text-sm text-blue-600 hover:underline">
            For You
          </a>
        )}
        {isModerator(me) && (
          <a
            href="/moderation"
            className="text-sm text-blue-600 hover:underline"
          >
            Moderation
          </a>
        )}
        <a href="/auth/logout" className="text-sm text-blue-600 hover:underline">
          Log out ({user.email ?? user.name})
        </a>
      </div>
    );
  }

  return (
    <a href="/auth/login" className="ml-auto text-sm text-blue-600 hover:underline">
      Log in
    </a>
  );
}
