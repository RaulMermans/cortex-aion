import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-08", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("Horizon quality observation becomes a persistent investigation", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/data/quality");
  await expect(page.getByRole("heading", { name: "Data Quality" })).toBeVisible();
  await page.getByRole("button", { name: "Contracts" }).click();
  await expect(page.getByText("fail").first()).toBeVisible();
  await page.getByRole("button", { name: "Add to investigation" }).first().click();
  await expect(page.getByRole("heading", { name: "Add to investigation" })).toBeVisible();
  const seeded = page.getByLabel("Existing investigation").locator("option", { hasText: "Investigate structural data contract violations" });
  await page.getByLabel("Existing investigation").selectOption((await seeded.getAttribute("value"))!);
  await page.getByRole("button", { name: "Attach evidence" }).click();
  await expect(page.getByRole("link", { name: "Open investigation" })).toBeVisible();
  await page.getByRole("link", { name: "Open investigation" }).click();
  await expect(page.getByRole("heading", { name: "Investigate structural data contract violations" })).toBeVisible();
  await page.getByRole("button", { name: "Hypotheses", exact: true }).click();
  await page.getByLabel("Hypothesis statement").fill("Source records include intentional synthetic defects.");
  await page.getByRole("button", { name: "Record hypothesis" }).click();
  await expect(page.getByRole("article").filter({ hasText: "Source records include intentional synthetic defects." })).toBeVisible();
  await page.getByRole("button", { name: "Findings", exact: true }).click();
  await page.getByLabel("Finding statement").fill("Local contract evaluation failed on the Quality Issues fixture.");
  await page.getByLabel("Finding limitations").fill("Synthetic data only.");
  await page.getByLabel("Finding assessment").selectOption("observed_fact");
  await page.getByRole("button", { name: "Record finding" }).click();
  await expect(page.getByRole("article").filter({ hasText: "Local contract evaluation failed on the Quality Issues fixture." })).toBeVisible();
  await page.getByRole("button", { name: "Decisions", exact: true }).click();
  await page.getByLabel("Decision statement").fill("Exclude the fixture from intelligence until rules are reviewed.");
  await page.getByLabel("Decision rationale").fill("Failed structural rules are documented locally.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.getByRole("article").filter({ hasText: "Exclude the fixture from intelligence until rules are reviewed." })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("article").filter({ hasText: "Exclude the fixture from intelligence until rules are reviewed." })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-investigation.png"), fullPage: true });
});

test("RetailSur historical investigation keeps facts distinct from hypotheses", async ({ page }) => {
  await page.goto("/w/retailsur/investigations");
  await expect(page.getByRole("heading", { name: "Investigations" })).toBeVisible();
  await expect(page.getByText("Incomplete store coverage — October 31, 2026")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-investigations-hub.png"), fullPage: true });
  await page.getByRole("link", { name: "Incomplete store coverage — October 31, 2026" }).click();
  await expect(page.getByText("Can the available October financial aggregates")).toBeVisible();
  await page.getByRole("button", { name: "Evidence", exact: true }).click();
  await expect(page.getByText("historical documented", { exact: false }).first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-evidence-inspector.png"), fullPage: true });
  await page.getByRole("button", { name: "Hypotheses", exact: true }).click();
  await expect(page.getByText("Demonstration").first()).toBeVisible();
  await expect(page.getByText("Incomplete source export")).toBeVisible();
  await page.getByRole("button", { name: "Decisions", exact: true }).click();
  await expect(page.getByText("proposed", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("does not approve or execute")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-decisions.png"), fullPage: true });
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export Markdown" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toContain("investigation");
  await page.goto("/w/horizon-hospitality/investigations");
  await expect(page.getByText("Incomplete store coverage — October 31, 2026")).toHaveCount(0);
  await page.goto("/w/retailsur/investigations");
  await page.getByRole("link", { name: "Incomplete store coverage — October 31, 2026" }).click();
  await expect(page.getByRole("heading", { name: "Incomplete store coverage — October 31, 2026" })).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-retailsur-investigation.png"), fullPage: true });
});
