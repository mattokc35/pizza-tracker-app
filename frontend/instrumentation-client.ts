// Phase 7 — Privacy & Hardening: Sentry browser error tracking.
// No-op unless NEXT_PUBLIC_SENTRY_DSN is set, matching the stub/no-op
// provider pattern used elsewhere (Auth0, geocoding, S3, AI tagging).
import * as Sentry from "@sentry/nextjs";

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;

if (dsn) {
  Sentry.init({
    dsn,
    environment: process.env.SENTRY_ENVIRONMENT || process.env.NODE_ENV,
    tracesSampleRate: Number(process.env.NEXT_PUBLIC_SENTRY_TRACES_SAMPLE_RATE || "0"),
  });
}

export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
