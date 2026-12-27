"use client";

import Stack from "@mui/material/Stack";
import MuiLink from "@mui/material/Link";
import NextLink from "next/link";
import { useAuthUser as useUser } from "@/lib/useAuthUser";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";

const linkSx = {
  fontSize: 14,
  fontWeight: 500,
  color: "text.secondary",
  "&:hover": { color: "text.primary" },
};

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
      <Stack direction="row" spacing={2.5} sx={{ alignItems: "center" }}>
        {me && (
          <MuiLink
            component={NextLink}
            href={`/profile/${encodeURIComponent(me.username)}`}
            underline="hover"
            sx={linkSx}
          >
            My profile
          </MuiLink>
        )}
        {me && (
          <MuiLink component={NextLink} href="/for-you" underline="hover" sx={linkSx}>
            For You
          </MuiLink>
        )}
        {isModerator(me) && (
          <MuiLink component={NextLink} href="/moderation" underline="hover" sx={linkSx}>
            Moderation
          </MuiLink>
        )}
        <MuiLink component={NextLink} href="/auth/logout" underline="hover" sx={linkSx}>
          Log out ({user.email ?? user.name})
        </MuiLink>
      </Stack>
    );
  }

  return (
    <MuiLink component={NextLink} href="/auth/login" underline="hover" sx={linkSx}>
      Log in
    </MuiLink>
  );
}
