import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-05", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("Horizon overview KPIs, grouped analysis, drill-down and saved view", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/overview");
  await expect(page.getByRole("heading", { name: "Horizon Hospitality" })).toBeVisible();
  await expect(page.getByRole("application", { name: "Room revenue over time" })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-overview.png"), fullPage: true });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Intelligence" }).click();
  await expect(page.getByRole("heading", { name: "Intelligence" })).toBeVisible();
  await page.getByRole("button", { name: /Total booking records/ }).click();
  await page.getByLabel("Period").selectOption("all");
  await page.getByLabel("Group by").selectOption({ label: "Booking status" });
  await page.getByLabel("Chart type").selectOption("table");
  await expect(page.getByRole("button", { name: "cancelled", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Filters" }).click();
  await page.getByLabel("Filter property").selectOption({ label: "Booking status" });
  await page.getByLabel("Filter value").fill("cancelled");
  await page.getByRole("button", { name: "Add filter" }).click();
  await page.getByRole("tab", { name: "Records" }).click();
  await expect(page.getByText("10 qualifying")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Supporting records" })).toBeVisible();
  await page.getByRole("tab", { name: "Source" }).click();
  await expect(page.getByText("Ontology revision")).toBeVisible();
  await page.getByLabel("View name").fill("Booking status mix");
  await page.getByRole("button", { name: "Save view" }).click();
  await expect(page.getByRole("button", { name: "Booking status mix", exact: true })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-intelligence.png"), fullPage: true });
});

test("saved view persists and RetailSur stays unavailable without Horizon data", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/intelligence");
  await expect(page.getByRole("heading", { name: "Intelligence" })).toBeVisible();
  await page.getByRole("button", { name: /Total booking records/ }).click();
  await page.getByLabel("View name").fill("Persisted bookings");
  await page.getByRole("button", { name: "Save view" }).click();
  await expect(page.getByRole("button", { name: "Persisted bookings", exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Persisted bookings", exact: true })).toBeVisible();
  await page.goto("/w/retailsur/intelligence");
  await expect(page.getByRole("heading", { name: "Intelligence" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Recorded net revenue/ })).toBeVisible();
  await expect(page.getByLabel("Result").getByText("Definition only").first()).toBeVisible();
  await expect(page.getByRole("button", { name: /Total booking records/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Persisted bookings", exact: true })).toHaveCount(0);
  await page.screenshot({ path: evidencePath("ui-retailsur-intelligence.png"), fullPage: true });
});
