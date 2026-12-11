import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-01", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("overview renders platform identity and capabilities", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Cortex Aion" })).toBeVisible();
  await expect(page.getByText("NYC 311 closure integrity")).toBeVisible();
  await expect(page.getByText("synthetic_demo")).toBeVisible();
});

test("navigation reaches the NYC 311 investigation and loads the batch", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Investigations" }).click();
  await page.getByRole("link", { name: "Open investigation" }).click();
  await expect(page.getByRole("heading", { name: "Closure integrity review" })).toBeVisible();
  await expect(page.getByText("Synthetic demo — not Azure-connected")).toBeVisible();
  await expect(page.getByText("Review required · Agency A")).toBeVisible();
  await expect(page.getByRole("button", { name: "Export evidence JSON" })).toBeEnabled();
});

test("settings shows backend health", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Settings / system status" })).toBeVisible();
  await expect(page.getByText("cortex-aion-api")).toBeVisible();
  await expect(page.getByText("not_configured")).toBeVisible();
});

test("investigation shows a clear error when the API is unreachable", async ({ page }) => {
  await page.route("**/cortex/api/**", (route) => route.abort());
  await page.goto("/investigations/nyc311");
  await expect(page.getByRole("alert").filter({ hasText: "Backend unavailable" })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-investigation-api-down.png"), fullPage: true });
});

test("capture sanitized UI evidence", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("synthetic_demo")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-overview.png"), fullPage: true });
  await page.goto("/investigations/nyc311");
  await expect(page.getByText("Review required · Agency A")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-investigation-nyc311.png"), fullPage: true });
  await page.goto("/settings");
  await expect(page.getByText("cortex-aion-api")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-settings.png"), fullPage: true });
});
