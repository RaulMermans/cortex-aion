import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-03", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("RetailSur Data Hub shows historical descriptors as not connected", async ({ page }) => {
  await page.goto("/w/retailsur/data/hub");
  await expect(page.getByRole("heading", { name: "RetailSur datasets" })).toBeVisible();
  await expect(page.getByText("ventas-2026-10", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Productos", exact: true })).toBeVisible();
  await expect(page.getByText("Registered, not connected").first()).toBeVisible();
  await page.getByRole("link", { name: "Ventas 2026-10" }).click();
  await expect(page.getByRole("heading", { name: "Ventas 2026-10" })).toBeVisible();
  await expect(page.getByText("registered but not connected").first()).toBeVisible();
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByText("Preview is unavailable because this dataset is not connected")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-data-hub.png"), fullPage: true });
});

test("Horizon synthetic dataset schema, profile, search, filter and pagination", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/hub");
  await expect(page.getByRole("heading", { name: "Horizon Hospitality datasets" })).toBeVisible();
  await page.getByRole("link", { name: "Guests" }).click();
  await expect(page.getByRole("heading", { name: "Guests" })).toBeVisible();
  await page.getByRole("button", { name: "Schema" }).click();
  await expect(page.getByText("guest_id")).toBeVisible();
  await page.getByRole("button", { name: "Profile" }).click();
  await expect(page.getByText("Rows", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Preview" }).click();
  await page.getByPlaceholder("Search").fill("G-0001");
  await expect(page.getByText("G-0001")).toBeVisible();
  await expect(page.getByText("G-0002")).toHaveCount(0);
  await page.getByPlaceholder("Search").fill("");
  await expect(page.getByText("G-0002")).toBeVisible();
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByText("G-0011")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-dataset.png"), fullPage: true });
});

test("upload CSV, survive refresh, new version, contract, reject malformed, archive/restore", async ({ page }) => {
  const slug = `e2e-uploads-${Date.now()}`;
  const name = `E2E Uploads ${slug}`;
  await page.goto("/w/horizon-hospitality/data/hub/new");
  await page.getByRole("button", { name: "Upload local file" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Slug").fill(slug);
  await page.getByText("I confirm this file or reference is authorized").click();
  await page.getByRole("button", { name: "Continue" }).click();
  const csv = "id,city\n1,Madrid\n2,Barcelona\n3,Valencia\n";
  await page.locator('input[type="file"]').setInputFiles({
    name: "e2e.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csv),
  });
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Register dataset" }).click();
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await page.getByRole("button", { name: "Versions" }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "e2e-v2.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("id,city,note\n1,Madrid,ok\n2,Barcelona,ok\n3,Valencia,ok\n4,Seville,ok\n"),
  });
  await page.getByRole("button", { name: "Register new version" }).click();
  await expect(page.getByText("Version 2")).toBeVisible();
  await page.getByRole("button", { name: "Compare latest two schemas" }).click();
  await expect(page.getByText("note")).toBeVisible();
  await page.getByRole("button", { name: "Contracts" }).click();
  await expect(page.getByRole("button", { name: "Create contract" })).toBeVisible();
  await page.getByLabel("Column", { exact: true }).selectOption({ label: "id" });
  await page.getByRole("button", { name: "Create contract" }).click();
  await expect(page.getByText("Contract saved.")).toBeVisible();
  await page.getByRole("button", { name: "Validate" }).click();
  await expect(page.getByText("\"status\": \"pass\"")).toBeVisible();
  await page.getByRole("button", { name: "Versions" }).click();
  await page.getByRole("button", { name: "Archive dataset" }).click();
  await expect(page.getByText("archived", { exact: false }).first()).toBeVisible();
  await page.getByRole("button", { name: "Restore dataset" }).click();
  await expect(page.getByText("active", { exact: false }).first()).toBeVisible();

  await page.goto("/w/horizon-hospitality/data/hub/new");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Name").fill("Bad JSON");
  await page.getByText("I confirm this file or reference is authorized").click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "bad.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify([{ id: "1", nested: { a: 1 } }])),
  });
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Register dataset" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
});

test("workspace switching does not leak datasets; Databricks reference stays disconnected", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/hub");
  await expect(page.getByRole("link", { name: "Guests", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Workspace Horizon Hospitality" }).click();
  await page.getByRole("option", { name: /RetailSur/ }).click();
  await expect(page).toHaveURL(/\/w\/retailsur\/data\/hub/);
  await expect(page.getByRole("link", { name: "Guests", exact: true })).toHaveCount(0);
  await expect(page.getByText("ventas-2026-10")).toBeVisible();

  await page.goto("/w/retailsur/data/hub/new");
  await page.getByRole("button", { name: "Databricks table reference" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  const slug = `external-bookings-${Date.now()}`;
  await page.getByLabel("Name").fill("External Bookings");
  await page.getByLabel("Slug").fill(slug);
  await page.getByText("I confirm this file or reference is authorized").click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Table").fill("gold_bookings");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Register dataset" }).click();
  await expect(page.getByRole("heading", { name: "External Bookings" })).toBeVisible();
  await expect(page.getByText("Registered, not connected").first()).toBeVisible();
  await page.getByRole("button", { name: "Profile" }).click();
  await expect(page.getByText("Profiling is not fabricated.")).toBeVisible();
});

test("backend unavailability is explicit on Data Hub", async ({ page }) => {
  await page.route("**/cortex/api/**", (route) => route.abort());
  await page.goto("/w/retailsur/data/hub");
  await expect(page.getByRole("alert").filter({ hasText: "Backend unavailable" })).toBeVisible();
});
