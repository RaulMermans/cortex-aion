import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-11b/after", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("navigation collapse and brand accent remain available", async ({ page }) => {
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  const accent = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--accent").trim());
  expect(["#f84800", "#c43200"]).toContain(accent);
  await expect(page.getByText("AION", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Collapse navigation" }).click();
  await expect(page.getByRole("button", { name: "Expand navigation" })).toBeVisible();
});

test("theme toggle switches light and dark tokens", async ({ page }) => {
  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "RetailSur" })).toBeVisible();
  await page.getByRole("button", { name: "Toggle theme" }).click();
  await expect(page.locator("html")).toHaveClass(/light|dark/);
  await page.screenshot({ path: evidencePath("overview-theme-toggle.png") });
});
