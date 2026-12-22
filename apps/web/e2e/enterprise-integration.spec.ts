import { expect, test } from "@playwright/test";

const shot = (name: string) => `../../evidence/sprint-12b/${name}`;

test("observed runs move from provider to investigation and stay labelled synthetic", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/pipelines");
  const observed = page.getByTestId("observed-runs");
  await expect(observed.getByText("synthetic demonstration").first()).toBeVisible();
  await observed.getByRole("button", { name: "Check for runs" }).click();
  await expect(observed.getByText("verified", { exact: true }).first()).toBeVisible();
  await expect(observed.getByRole("button", { name: "Add to investigation" }).first()).toBeVisible();
  await expect(page.getByText("Not connected", { exact: true })).toBeVisible();
  await page.screenshot({ path: shot("ui-observed-runs.png"), fullPage: true });

  await page.goto("/w/horizon-hospitality/intelligence");
  await page.getByRole("button", { name: /Total booking records/ }).click();
  await page.getByLabel("Period").selectOption("all");
  await expect(page.getByLabel("Result").getByText("40", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Synthetic", { exact: true }).first()).toBeVisible();
});

test("a live metric shows its source, and an unavailable one shows no number", async ({ page }) => {
  // The provider answers are simulated in the browser. This checks presentation, not Azure.
  let down = false;
  await page.route("**/intelligence/analyze", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    const source = { connection_id: "c1", source_resource: "fixture.gold.daily", source_version: "7", data_from: "2026-01-01", data_through: "2026-01-31", observed_at: "2026-02-01T08:00:00+00:00" };
    const live = { execution_mode: "live", status: "ok", value: "175.75", currency: "EUR", series: [], source_row_count: null };
    const failed = { execution_mode: "unavailable", status: "provider_unavailable", value: null, series: [], source_row_count: null, message: "SQL Warehouse is not running. Cortex Aion will not start it." };
    await route.fulfill({ response, json: { ...body, insights: [], result: { ...body.result, ...(down ? failed : live), provenance: { ...body.result.provenance, ...source } } } });
  });
  await page.goto("/w/horizon-hospitality/intelligence");
  await expect(page.getByText("€175.75")).toBeVisible();
  await expect(page.getByText("Live", { exact: true })).toBeVisible();
  await expect(page.getByTestId("result-source")).toContainText("fixture.gold.daily · version 7");
  await expect(page.getByRole("tab", { name: "Records" })).toHaveCount(0);
  await page.screenshot({ path: shot("ui-live-metric-simulated.png") });

  down = true;
  await page.getByLabel("Compare with").selectOption("none");
  await expect(page.getByText("Unavailable", { exact: true })).toBeVisible();
  await expect(page.getByText("SQL Warehouse is not running.", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("€175.75")).toHaveCount(0);
});
