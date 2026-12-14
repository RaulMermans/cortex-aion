import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-02", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

async function createBlankWorkspace(page: import("@playwright/test").Page, name: string, slug: string) {
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  await page.getByRole("button", { name: "Workspace RetailSur" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page.getByLabel("Slug").fill(slug);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /Blank workspace/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page).toHaveURL(new RegExp(`/w/${slug}/overview`));
  await expect(page.getByRole("heading", { name })).toBeVisible();
}

test("switch from RetailSur to Horizon Hospitality changes URL and context", async ({ page }) => {
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  await page.getByRole("button", { name: "Workspace RetailSur" }).click();
  await page.getByRole("option", { name: /Horizon Hospitality/ }).click();
  await expect(page).toHaveURL(/\/w\/horizon-hospitality\/overview/);
  await expect(page.getByRole("heading", { name: "Horizon Hospitality" })).toBeVisible();
  await expect(page.getByText("synthetic", { exact: false }).first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Commerce" })).toHaveCount(0);
});

test("create a workspace, refresh, and persist", async ({ page }) => {
  const slug = `e2e-atlas-${Date.now()}`;
  await createBlankWorkspace(page, "E2E Atlas", slug);
  await page.screenshot({ path: evidencePath("ui-workspace-create.png"), fullPage: true });
  await page.reload();
  await expect(page.getByRole("heading", { name: "E2E Atlas" })).toBeVisible();
});

test("edit configuration, disable a module, and block direct access", async ({ page }) => {
  const slug = `e2e-modules-${Date.now()}`;
  await page.goto("/w/retailsur/overview");
  await page.getByRole("button", { name: "Workspace RetailSur" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Module Lab");
  await page.getByLabel("Slug").fill(slug);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: /General business/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Module Lab" })).toBeVisible();
  await page.goto(`/w/${slug}/settings/workspaces`);
  const intelligence = page.getByLabel("Enable Intelligence");
  await expect(intelligence).toBeChecked();
  await intelligence.uncheck();
  const [saved] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/configuration") && response.request().method() === "PATCH"),
    page.getByRole("button", { name: "Save module configuration" }).click(),
  ]);
  expect(saved.ok()).toBeTruthy();
  expect((await saved.json()).configuration.enabled_modules).not.toContain("intelligence");
  await page.goto(`/w/${slug}/overview`);
  await expect(page.getByRole("heading", { name: "Module Lab" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Intelligence", exact: true })).toHaveCount(0);
  await expect(page.locator(`a[href="/w/${slug}/intelligence"]`)).toHaveCount(0);
  await page.goto(`/w/${slug}/intelligence`);
  await expect(page.getByRole("heading", { name: "Intelligence is disabled" })).toBeVisible();
});

test("archive and restore a user workspace", async ({ page }) => {
  const slug = `e2e-archive-${Date.now()}`;
  const name = `Archive Target ${slug}`;
  await createBlankWorkspace(page, name, slug);
  await page.goto(`/w/${slug}/settings/workspaces`);
  const card = page.locator("li").filter({ hasText: name });
  await card.getByRole("button", { name: "Archive" }).click();
  const [archived] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/archive") && response.request().method() === "POST"),
    page.getByRole("button", { name: "Archive workspace", exact: true }).click(),
  ]);
  expect(archived.ok()).toBeTruthy();
  await expect(page).not.toHaveURL(new RegExp(`/w/${slug}/settings/workspaces`));
  await page.goto("/w/retailsur/settings/workspaces");
  await expect(page.getByText(name, { exact: true })).toBeVisible();
  const [restored] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/restore") && response.request().method() === "POST"),
    page.locator("li").filter({ hasText: name }).getByRole("button", { name: "Restore" }).click(),
  ]);
  expect(restored.ok()).toBeTruthy();
  await page.goto(`/w/${slug}/overview`);
  await expect(page.getByRole("heading", { name })).toBeVisible();
});

test("unknown workspace does not substitute another business", async ({ page }) => {
  await page.goto("/w/does-not-exist/overview");
  await expect(page.getByRole("heading", { name: "Workspace not found" })).toBeVisible();
  await expect(page.getByText("No other workspace was substituted")).toBeVisible();
  await expect(page.getByRole("heading", { name: "RetailSur" })).toHaveCount(0);
});

test("backend unavailability is explicit on workspace routes", async ({ page }) => {
  await page.route("**/cortex/api/**", (route) => route.abort());
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("alert").filter({ hasText: "Backend unavailable" })).toBeVisible();
});
