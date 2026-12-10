import { withSentryConfig } from "@sentry/nextjs/config";

/** @type {import('next').NextConfig} */
const nextConfig = {};

// Phase 7 — Privacy & Hardening: Sentry build-time instrumentation +
// source map upload. Source map upload is itself a no-op locally/in CI
// without SENTRY_AUTH_TOKEN/SENTRY_ORG/SENTRY_PROJECT set, so this wrapper
// is always safe to apply regardless of whether Sentry is configured.
export default withSentryConfig(nextConfig, {
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
  silent: !process.env.CI,
  telemetry: false,
});
