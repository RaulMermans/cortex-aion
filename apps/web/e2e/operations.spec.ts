import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-07", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("RetailSur pipelines, historical lakehouse evidence and Azure not live", async ({ page }) => {
  await page.goto("/w/retailsur/data/pipelines");
  await expect(page.getByRole("heading", { name: "Pipelines" })).toBeVisible();
  await expect(page.getByText("Not connected", { exact: true })).toBeVisible();
  await expect(page.getByText("RetailSur lakehouse workflow").first()).toBeVisible();
  await expect(page.getByText("historical documented").first()).toBeVisible();
  await page.getByRole("link", { name: "RetailSur lakehouse workflow" }).first().click();
  await expect(page.getByRole("heading", { name: "RetailSur lakehouse workflow" })).toBeVisible();
  await expect(page.getByText("105,275 = 1,500 + 103,093 + 682")).toBeVisible();
  await expect(page.getByText("Unknown").first()).toBeVisible();
  await page.getByRole("button", { name: "Topology" }).click();
  await expect(page.getByText("Bronze", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("documented definition", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Retry" })).toHaveCount(0);
  await page.screenshot({ path: evidencePath("ui-retailsur-pipelines.png"), fullPage: true });
  await page.goto("/w/retailsur/data/quality");
  await expect(page.getByRole("heading", { name: "Data Quality" })).toBeVisible();
  await page.getByRole("button", { name: "Quarantine" }).click();
  await expect(page.getByText("682 records")).toBeVisible();
  await expect(page.getByText("Records unavailable")).toBeVisible();
  await page.getByRole("button", { name: "Providers" }).click();
  await expect(page.getByText("Azure Data Factory monitoring")).toBeVisible();
  await expect(page.getByText("verified_live")).toHaveCount(0);
  await page.screenshot({ path: evidencePath("ui-retailsur-quality.png"), fullPage: true });
});

test("Horizon local contracts, lineage and freshness", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/quality");
  await expect(page.getByRole("heading", { name: "Data Quality" })).toBeVisible();
  await page.getByRole("button", { name: "Contracts" }).click();
  await expect(page.getByRole("link", { name: "Quality issues (test)" }).first()).toBeVisible();
  await expect(page.getByText("fail").first()).toBeVisible();
  await expect(page.getByText("locally observed").first()).toBeVisible();
  await page.getByRole("button", { name: "Quarantine" }).click();
  await expect(page.getByText("not quarantined", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: "Open in Data Hub" }).click();
  await expect(page.getByRole("heading", { name: "Quality issues (test)" })).toBeVisible();
  await page.goto("/w/horizon-hospitality/data/quality");
  await page.getByRole("button", { name: "Lineage" }).click();
  await expect(page.getByText("Explicit application references only.")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-lineage.png"), fullPage: true });
  await page.getByRole("button", { name: "Freshness" }).click();
  await expect(page.getByText("Bookings", { exact: true })).toBeVisible();
  await expect(page.getByText("fresh", { exact: false }).first()).toBeVisible();
  await page.getByRole("button", { name: "Alerts" }).click();
  await expect(page.getByText("evaluated when this page is requested", { exact: false })).toBeVisible();
});
