import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-10", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("Horizon proposal, validation, decision and audit", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/approvals");
  await expect(page.getByRole("heading", { name: "Approvals" })).toBeVisible();
  await page.getByLabel("Filter by status").selectOption("pending_approval");
  await expect(page.getByText("Seeded Horizon journey")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-approvals-before.png"), fullPage: true });
  await page.getByText("Seeded Horizon journey").click();
  await expect(page.getByRole("heading", { name: "Record investigation follow-up" })).toBeVisible();
  await page.getByLabel("Decision rationale").fill("Approve the labelled synthetic follow-up.");
  await page.getByRole("button", { name: "Approve" }).click();
  const panel = page.getByRole("complementary", { name: "Proposal detail" });
  await expect(panel).toContainText("approved");
  await page.getByRole("button", { name: "Record follow-up" }).click();
  await expect(panel).toContainText("Local record");
  await expect(panel).toContainText("Proposal approved");
  await page.screenshot({ path: evidencePath("ui-horizon-approval.png"), fullPage: true });
  await page.goto("/w/horizon-hospitality/automations");
  await expect(page.getByRole("heading", { name: "Governance" })).toBeVisible();
  await expect(page.getByText("Record investigation follow-up").first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-governance-overview.png"), fullPage: true });
});

test("RetailSur blocked pipeline rerun and connection restriction", async ({ page }) => {
  await page.goto("/w/retailsur/data/pipelines");
  await expect(page.getByRole("heading", { name: "Pipelines" })).toBeVisible();
  await page.getByRole("button", { name: "Catalog" }).click();
  await page.getByRole("button", { name: "Propose rerun" }).click();
  await expect(page.getByRole("heading", { name: "Request pipeline rerun" })).toBeVisible();
  await page.getByRole("button", { name: "Create proposal" }).click();
  await page.getByRole("link", { name: "Open in Approvals" }).click();
  await expect(page.getByRole("heading", { name: "Approvals" })).toBeVisible();
  const panel = page.getByRole("complementary", { name: "Proposal detail" });
  await expect(panel).toContainText("blocked");
  await expect(panel).toContainText("External execution is not available");
  await page.screenshot({ path: evidencePath("ui-retailsur-blocked.png"), fullPage: true });
  await page.goto("/w/retailsur/automations");
  await expect(page.getByText("No Data Factory connection", { exact: false })).toBeVisible();
});
