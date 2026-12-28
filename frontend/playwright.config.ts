import { defineConfig, devices } from "@playwright/test";

// E2E suite (Phase 7 — Privacy & Hardening). Runs against the full
// docker-compose stack (frontend on :3000, backend on :8001), which starts
// every provider in stub mode (geocoding, storage, AI tagging, concierge
// LLM, and — just for this stack — a frontend Auth0 bypass; see
// lib/useAuthUser.ts) so the suite needs no real third-party credentials.
//
// Bring the stack up before running these tests:
//   docker compose up -d --wait
//   npx playwright test
//   docker compose down
//
// The suite's final test permanently deletes the single shared stub user
// (`auth0|stub-user-0001`); the backend intentionally rejects any later
// login attempt for that same identity (see
// app.auth.get_or_create_current_user). Re-running the suite against the
// *same* Postgres volume will therefore fail every test with 401s — use
// `docker compose down -v` (not just `down`) to reset the db volume
// before re-running locally. A fresh CI run always starts from an empty
// volume, so this doesn't affect CI.
//
// `BASE_URL` lets CI/local runs point at a different host/port if needed.
const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  // The account-deletion flow permanently deletes the single shared stub
  // user that every other test authenticates as, so the whole suite must
  // run as one serial sequence in a single worker (see e2e/critical-flows
  // .spec.ts, which deletes the account in its final test).
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  // 45s (vs. Playwright's 30s default): `next dev`'s on-demand
  // per-route compilation (this stack doesn't run a production build)
  // can make a route's first hit slow, especially on CI runners.
  timeout: 45_000,
  // `expect(...).toBeVisible()` etc. default to a 5s poll timeout, which is
  // too short for the same on-demand-compile slowness `actionTimeout` above
  // accounts for (e.g. the first hit of a route after a redirect can take
  // several seconds to compile under `next dev`). Match it to actionTimeout
  // so assertions get the same grace period as actions.
  expect: {
    timeout: 45_000,
  },
  use: {
    baseURL,
    trace: "retain-on-failure",
    actionTimeout: 45_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
