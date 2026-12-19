import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-02", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("overview opens RetailSur as the primary workspace", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/w\/[^/]+\/overview/);
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  await expect(page).toHaveURL(/\/w\/retailsur\/overview/);
  await expect(page.getByText("Definition only").first()).toBeVisible();
  await expect(page.getByText("No financial metrics are shown here.")).toBeVisible();
  await expect(page.getByText("NYC 311")).toHaveCount(0);
});

test("legacy NYC 311 route remains independently available", async ({ page }) => {
  await page.goto("/investigations/nyc311");
  await expect(page.getByRole("heading", { name: "NYC 311 closure integrity" })).toBeVisible();
  await expect(page.getByText("Legacy route")).toBeVisible();
  await expect(page.getByText("Synthetic demo — not Azure-connected")).toBeVisible();
  await expect(page.getByText("Review required · Agency A")).toBeVisible();
});

test("settings shows backend health inside the workspace", async ({ page }) => {
  await page.goto("/w/retailsur/settings");
  await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "System" }).click();
  await expect(page.getByRole("heading", { name: "Settings / system status" })).toBeVisible();
  await expect(page.getByText("cortex-aion-api")).toBeVisible();
  await expect(page.getByText("not_configured")).toBeVisible();
});

test("investigation shows a clear error when the API is unreachable", async ({ page }) => {
  await page.route("**/cortex/api/**", (route) => route.abort());
  await page.goto("/investigations/nyc311");
  await expect(page.getByRole("alert").filter({ hasText: "Backend unavailable" })).toBeVisible();
});

test("capture sanitized UI evidence", async ({ page }) => {
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-overview.png"), fullPage: true });
  await page.goto("/w/horizon-hospitality/overview");
  await expect(page.getByRole("heading", { name: "Horizon Hospitality" })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-overview.png"), fullPage: true });
  await page.goto("/investigations/nyc311");
  await expect(page.getByText("Review required · Agency A")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-legacy-nyc311.png"), fullPage: true });
  await page.goto("/w/retailsur/settings");
  await page.getByRole("button", { name: "System" }).click();
  await expect(page.getByText("cortex-aion-api")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-settings.png"), fullPage: true });
});
