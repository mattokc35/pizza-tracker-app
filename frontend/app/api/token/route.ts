import { getAccessToken } from "@auth0/nextjs-auth0";
import { NextResponse } from "next/server";

/**
 * Dev-only convenience route: returns the logged-in user's Auth0 access
 * token as JSON, so you can copy it and test the backend directly, e.g.
 *
 *   curl -H "Authorization: Bearer <token>" http://localhost:8000/me
 *
 * Requires a real Auth0 tenant configured (see docs/AUTH0_SETUP.md) and an
 * active session (visit /api/auth/login first). Remove this route before
 * shipping to production — it's a debugging aid only.
 */
export async function GET() {
  try {
    const { accessToken } = await getAccessToken();
    return NextResponse.json({ accessToken });
  } catch (err) {
    return NextResponse.json(
      {
        error:
          "Not logged in, or Auth0 isn't configured yet. Visit /api/auth/login first.",
        detail: err instanceof Error ? err.message : String(err),
      },
      { status: 401 }
    );
  }
}
