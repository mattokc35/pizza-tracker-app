// Phase 7 — Privacy & Hardening: Node.js / Edge runtime Sentry init hook.
// Each config file is itself a no-op unless SENTRY_DSN is set.
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("./sentry.server.config");
  }

  if (process.env.NEXT_RUNTIME === "edge") {
    await import("./sentry.edge.config");
  }
}
