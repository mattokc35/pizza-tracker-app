import { test, expect } from "@playwright/test";

/**
 * Critical-path E2E suite (Phase 7 — Privacy & Hardening), run against the
 * docker-compose stack with every provider in stub mode (see
 * playwright.config.ts). All tests share the single stub user that
 * AUTH_STUB_MODE/NEXT_PUBLIC_AUTH_STUB_MODE simulate, so they run as one
 * serial sequence — the final test permanently deletes that user's
 * account, which would break authentication for any test that ran after
 * it, so "account deletion" must stay last.
 */
test.describe.configure({ mode: "serial" });

// A fixed address whose deterministic stub-geocoded coordinates (see
// backend/app/geocoding.py's StubGeocoder: sha256("1 e2e test plaza, pizzatown")
// hashed onto a +/-8 degree spread around (39.8283, -98.5795)) are
// precomputed below, so the "near me" test can set the browser's
// geolocation to the exact same point and reliably land inside the
// 3-mile "near me" search radius without depending on a real geocoder.
const E2E_PIZZERIA_ADDRESS = "1 E2E Test Plaza, Pizzatown";
const E2E_PIZZERIA_COORDS = { latitude: 33.11728784158734, longitude: -91.74818756522247 };

// Set by the first test and reused by the "near me" test below, so that
// re-running the suite (or leftover pizzerias from earlier runs sharing
// the same stub user/address) can't produce a name collision: each run
// uses a fresh timestamped name and matches on it exactly.
let pizzeriaName: string;

test("rating submission: create a pizzeria, add a slice, and submit a rating", async ({
  page,
}) => {
  pizzeriaName = `E2E Pizzeria ${Date.now()}`;

  await page.goto("/pizzerias/new");
  await page.getByLabel("Name").fill(pizzeriaName);
  await page.getByLabel("Address").fill(E2E_PIZZERIA_ADDRESS);
  await page.getByRole("button", { name: "Create Pizzeria" }).click();

  await page.waitForURL(/\/pizzerias\/[^/]+$/);
  await expect(page.getByRole("heading", { name: pizzeriaName })).toBeVisible();

  await page.getByRole("link", { name: "Add slice" }).click();
  await page.waitForURL(/\/pizzerias\/[^/]+\/slices\/new$/);
  await page.getByLabel("Style Name").fill("Neapolitan");
  await page.getByRole("button", { name: "Add Slice" }).click();

  await page.waitForURL(/\/pizzerias\/[^/]+$/);
  await page.getByRole("link", { name: "Rate this slice" }).click();
  await page.waitForURL(/\/slices\/[^/]+\/rate$/);

  // All 19 required sliders default to 5, so the form can be submitted
  // without touching them.
  await page.getByRole("button", { name: "Submit Rating" }).click();
  await expect(page.getByText("Rating submitted!")).toBeVisible();
});

test("map search: near me shows the pizzeria created above", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation(E2E_PIZZERIA_COORDS);

  await page.goto("/map");
  await page.getByRole("button", { name: "Near Me" }).click();

  await expect(
    page.getByText(/Showing pizzerias within \d+ miles of your location/)
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: pizzeriaName, exact: true })
  ).toBeVisible();
});

test("concierge chat: stub LLM replies to a plain greeting", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText(pizzeriaName, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Toggle pizza concierge chat" }).click();
  await page.getByPlaceholder("Ask the concierge...").fill("hi there");
  await page.getByRole("button", { name: "Send" }).click();

  await expect(page.getByText("Hey! I'm the pizza concierge")).toBeVisible();
});

test("data export: downloads the current user's data", async ({ page }) => {
  await page.goto("/preferences");
  await expect(page.getByRole("heading", { name: "Account" })).toBeVisible();

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export my data" }).click();
  const download = await downloadPromise;

  expect(download.suggestedFilename()).toMatch(/\.json$/);
});

test("account deletion: deletes the current user's account (must run last)", async ({
  page,
}) => {
  await page.goto("/preferences");
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page.getByText("Are you sure? This can't be undone.")).toBeVisible();
  await page.getByRole("button", { name: "Yes, delete my account" }).click();

  await expect(page.getByText(/Your account has been deleted/)).toBeVisible();
});
