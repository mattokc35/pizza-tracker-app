import { NextResponse, type NextRequest } from "next/server";
import { auth0 } from "@/lib/auth0";

// Mounts the Auth0 v4 SDK's auth routes and manages the session cookie:
//   /auth/login, /auth/logout, /auth/callback, /auth/profile,
//   /auth/access-token, /auth/backchannel-logout
//
// In stub mode there's no real Auth0 tenant configured (AUTH0_DOMAIN/
// AUTH0_CLIENT_ID are placeholders), so constructing/using the real
// Auth0Client throws. useAuthUser()/NavAuth already avoid linking to
// these routes when NEXT_PUBLIC_AUTH_STUB_MODE="true", but someone could
// still navigate to e.g. /auth/login directly. Short-circuit here too so
// that path always redirects home instead of hitting the real SDK.
export async function middleware(request: NextRequest) {
  if (
    process.env.NEXT_PUBLIC_AUTH_STUB_MODE === "true" &&
    request.nextUrl.pathname.startsWith("/auth/")
  ) {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return auth0.middleware(request);
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt).*)",
  ],
};
