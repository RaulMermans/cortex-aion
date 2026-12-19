import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-09c", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("connection verification states and governed disabling", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/connections");
  await expect(page.getByRole("heading", { name: "Integration Hub" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Connections" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Horizon synthetic catalog" })).toBeVisible();
  await page.getByRole("link", { name: "Horizon synthetic catalog" }).click();
  await expect(page.getByText("unverified", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Verify" }).click();
  await expect(page.getByText("operational", { exact: true }).first()).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: "Disable" }).click();
  await expect(page.getByText("disabled", { exact: false }).first()).toBeVisible();
  await page.getByRole("button", { name: "Enable" }).click();
  await page.screenshot({ path: evidencePath("ui-connections-lifecycle.png"), fullPage: true });
});

test("asset discovery, registration and Data Hub inspection", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/connections");
  await page.getByRole("link", { name: "Horizon synthetic catalog" }).click();
  await page.getByRole("button", { name: "Verify" }).click();
  await expect(page.getByText("operational", { exact: true }).first()).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: "assets" }).click();
  await page.getByRole("button", { name: "Discover authorized assets" }).click();
  await expect(page.getByText("horizon_demo.hospitality.bookings")).toBeVisible();
  await page
    .getByRole("row", { name: /horizon_demo\.hospitality\.bookings/ })
    .getByRole("button", { name: "Inspect" })
    .click();
  await expect(page.getByText("booking_id")).toBeVisible();
  await page.getByRole("button", { name: "Register selected dataset" }).click();
  await expect(page).toHaveURL(/\/data\/hub/);
  await expect(page.getByRole("link", { name: /bookings · Horizon synthetic catalog/ })).toBeVisible();
  await page.getByRole("link", { name: /bookings · Horizon synthetic catalog/ }).click();
  await expect(page.getByRole("heading", { name: /bookings · Horizon synthetic catalog/ })).toBeVisible();
  await expect(page.getByText("synthetic", { exact: false }).first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-discovery-data-hub.png"), fullPage: true });
});
