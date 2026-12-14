import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-04", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("Horizon ontology graph, entity inspector and validation", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/ontology");
  await expect(page.getByRole("heading", { name: /Horizon Hospitality ontology/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Guest", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Guest", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Guest" })).toBeVisible();
  await expect(page.getByText("Guests")).toBeVisible();
  await expect(page.getByText("Identity confirmed")).toBeVisible();
  await page.getByRole("button", { name: "Run ontology validation" }).click();
  await expect(page.getByText("valid", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("Identity values are unique").first()).toBeVisible();
  await page.getByRole("button", { name: "Graph" }).click();
  await page.screenshot({ path: evidencePath("ui-horizon-ontology-graph.png"), fullPage: true });
});

test("author entity, relationship, metric, publish and persist", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/ontology");
  await page.getByRole("button", { name: "New entity" }).click();
  await page.getByLabel("Name").fill("Night audit flag");
  await page.getByLabel("Mapped dataset").selectOption({ label: "Quality issues (test)" });
  await expect(page.getByLabel("Property name 1")).toBeVisible();
  await page.getByText("I confirm this identity property is the business identifier").click();
  await page.getByRole("button", { name: "Save entity" }).click();
  await expect(page.getByRole("button", { name: "Night audit flag" })).toBeVisible();
  await page.getByRole("button", { name: "New relationship" }).click();
  await page.getByLabel("Relationship name").fill("flags guest");
  await page.getByLabel("Source entity").selectOption({ label: "Guest" });
  await page.getByLabel("Target entity").selectOption({ label: "Night audit flag" });
  await page.getByLabel("Source property").selectOption({ label: "Guest ID" });
  await page.getByLabel("Target property").selectOption({ label: "guest id" });
  await page.getByRole("button", { name: "Save relationship" }).click();
  await page.getByRole("button", { name: "Relationships", exact: true }).click();
  await expect(page.getByText("flags guest", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "New metric" }).click();
  await page.getByLabel("Name").fill("Quality record count");
  await page.getByLabel("Entity").selectOption({ label: "Night audit flag" });
  await page.getByRole("button", { name: "Save metric definition" }).click();
  await page.getByRole("button", { name: "Metrics", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Quality record count" })).toBeVisible();
  const [validated] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/ontology/validate") && response.request().method() === "POST"),
    page.getByRole("button", { name: "Run ontology validation" }).click(),
  ]);
  expect(validated.ok()).toBeTruthy();
  const [published] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/ontology/publish") && response.request().method() === "POST"),
    page.getByRole("button", { name: "Publish revision" }).click(),
  ]);
  expect(published.ok()).toBeTruthy();
  await expect(page.getByRole("button", { name: "Revisions", exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Night audit flag" })).toBeVisible();
  await page.getByRole("button", { name: "Metrics" }).click();
  await expect(page.getByRole("heading", { name: "Quality record count" })).toBeVisible();
});

test("RetailSur ontology stays unverified and does not show Horizon guests", async ({ page }) => {
  await page.goto("/w/retailsur/data/ontology");
  await expect(page.getByRole("heading", { name: /RetailSur ontology/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Customer", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Guest", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Customer", exact: true }).click();
  await expect(page.getByText("registered_not_connected")).toBeVisible();
  await page.getByRole("button", { name: "Run ontology validation" }).click();
  await expect(page.getByText("cannot be record-validated").first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-ontology.png"), fullPage: true });
});
