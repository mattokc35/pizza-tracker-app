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

// Larger touch target + full-width tap area for the mobile nav drawer
// (see AppHeader's "vertical" usage), vs. the compact horizontal links
// used in the desktop toolbar.
const verticalLinkSx = {
  ...linkSx,
  fontSize: 15,
  display: "block",
  py: 0.5,
};

export interface NavAuthProps {
  /** "horizontal" (default) renders the compact inline desktop links.
   * "vertical" renders full-width, larger-touch-target links for use
   * inside the mobile nav Drawer (see AppHeader). */
  variant?: "horizontal" | "vertical";
  /** Called after a link is clicked — used by the mobile Drawer to close
   * itself on navigation. */
  onNavigate?: () => void;
}

/**
 * Shows login/logout links once a real Auth0 tenant is wired up (see
 * `lib/auth0.ts`). Until then `useUser()` simply reports no session, so
 * this renders the "Log in" link — it's a correct, inert drop-in.
 *
 * Also shows a link to the current user's own profile, and (when their
 * effective role is moderator/admin) a link to the moderation queue.
 */
export function NavAuth({ variant = "horizontal", onNavigate }: NavAuthProps) {
  const { user, isLoading } = useUser();
  const { me } = useCurrentUser();

  if (isLoading) {
    return null;
  }

  const itemSx = variant === "vertical" ? verticalLinkSx : linkSx;

  if (user) {
    return (
      <Stack
        direction={variant === "vertical" ? "column" : "row"}
        spacing={variant === "vertical" ? 0.5 : 2.5}
        sx={{ alignItems: variant === "vertical" ? "stretch" : "center" }}
      >
        {me && (
          <MuiLink
            component={NextLink}
            href={`/profile/${encodeURIComponent(me.username)}`}
            underline="hover"
            sx={itemSx}
            onClick={onNavigate}
          >
            My profile
          </MuiLink>
        )}
        {me && (
          <MuiLink
            component={NextLink}
            href="/for-you"
            underline="hover"
            sx={itemSx}
            onClick={onNavigate}
          >
            For You
          </MuiLink>
        )}
        {isModerator(me) && (
          <MuiLink
            component={NextLink}
            href="/moderation"
            underline="hover"
            sx={itemSx}
            onClick={onNavigate}
          >
            Moderation
          </MuiLink>
        )}
        <MuiLink
          component={NextLink}
          href="/auth/logout"
          underline="hover"
          sx={itemSx}
          onClick={onNavigate}
        >
          Log out ({user.email ?? user.name})
        </MuiLink>
      </Stack>
    );
  }

  return (
    <MuiLink
      component={NextLink}
      href="/auth/login"
      underline="hover"
      sx={itemSx}
      onClick={onNavigate}
    >
      Log in
    </MuiLink>
  );
}
