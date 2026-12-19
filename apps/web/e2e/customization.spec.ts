import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-11a", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("create a workspace from a template, configure dashboard, and persist after reload", async ({ page }) => {
  const slug = `e2e-custom-${Date.now()}`;
  await page.goto("/w/retailsur/overview");
  await page.getByRole("button", { name: "Workspace RetailSur" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Customization Lab");
  await page.getByLabel("Slug").fill(slug);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /Hospitality and services/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Customization Lab" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Workspace setup" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Commerce", exact: true })).toHaveCount(0);
  await page.screenshot({ path: evidencePath("ui-workspace-setup.png"), fullPage: true });
  await page.goto(`/w/${slug}/settings`);
  await page.getByRole("button", { name: "Dashboard" }).click();
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/configuration") && response.request().method() === "PATCH"),
    page.getByRole("button", { name: "Add Quality" }).click(),
  ]);
  await page.screenshot({ path: evidencePath("ui-dashboard-settings.png"), fullPage: true });
  await page.reload();
  await page.getByRole("button", { name: "Dashboard" }).click();
  await expect(page.getByText("Data quality").first()).toBeVisible();
});

test("hide an optional module, persist navigation, and keep integration restrictions visible", async ({ page }) => {
  const slug = `e2e-nav-${Date.now()}`;
  await page.goto("/w/retailsur/overview");
  await page.getByRole("button", { name: "Workspace RetailSur" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Nav Lab");
  await page.getByLabel("Slug").fill(slug);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /Retail and commerce/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Nav Lab" })).toBeVisible();
  await page.goto(`/w/${slug}/settings`);
  await page.getByRole("button", { name: "Modules" }).click();
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Commerce", exact: true })).toBeVisible();
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/configuration") && response.request().method() === "PATCH"),
    page.getByLabel("Enable Commerce").click(),
  ]);
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Commerce", exact: true })).toHaveCount(0);
  await expect(page.getByLabel("Enable Investigations")).toBeDisabled();
  await page.reload();
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Commerce", exact: true })).toHaveCount(0);
  await page.goto("/w/horizon-hospitality/data/connections");
  await expect(page.getByRole("heading", { name: "Integration Hub" })).toBeVisible();
  await expect(page.getByText("Microsoft Foundry")).toBeVisible();
  await expect(page.getByText("Azure Databricks")).toBeVisible();
  await expect(page.getByText("password")).toHaveCount(0);
  await page.screenshot({ path: evidencePath("ui-integration-hub.png"), fullPage: true });
  await page.goto("/w/retailsur/overview");
  await expect(page.getByText("No financial metrics are shown here.").first()).toBeVisible();
  await expect(page.getByText("Definition only").first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-overview.png"), fullPage: true });
  await page.goto("/w/horizon-hospitality/overview");
  await expect(page.getByText("Total booking records").first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-overview.png"), fullPage: true });
});
