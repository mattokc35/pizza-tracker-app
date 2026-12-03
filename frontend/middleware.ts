import type { NextRequest } from "next/server";
import { auth0 } from "@/lib/auth0";

// Mounts the Auth0 v4 SDK's auth routes and manages the session cookie:
//   /auth/login, /auth/logout, /auth/callback, /auth/profile,
//   /auth/access-token, /auth/backchannel-logout
export async function middleware(request: NextRequest) {
  return auth0.middleware(request);
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt).*)",
  ],
};
