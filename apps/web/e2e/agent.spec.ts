import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-09b", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("contextual Aion panel attaches Horizon metric context and persists a conversation", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/intelligence");
  await expect(page.getByRole("heading", { name: "Intelligence" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Total booking records/ })).toBeVisible();
  await page.getByRole("button", { name: "Toggle Aion panel" }).click();
  await expect(page.getByRole("complementary", { name: "Aion panel" })).toBeVisible();
  await expect(page.getByText("Foundry not connected")).toBeVisible();
  await expect(page.getByText("Total booking records")).toBeVisible();
  const panel = page.getByRole("complementary", { name: "Aion panel" });
  await page.locator("#aion-panel-composer").fill("What are the main business metrics?");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByRole("article").filter({ hasText: "What are the main business metrics?" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(panel.getByRole("status")).toContainText("Microsoft Foundry agent not connected");
  await page.reload();
  await page.getByRole("button", { name: "Toggle Aion panel" }).click();
  await expect(page.getByRole("complementary", { name: "Aion panel" }).getByRole("article").filter({ hasText: "What are the main business metrics?" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Aion panel" }).getByRole("status")).toContainText(
    "Microsoft Foundry agent not connected",
  );
  await page.screenshot({ path: evidencePath("ui-aion-panel.png"), fullPage: true });
});

test("harness evidence, timeline, persistence and workspace isolation", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/agent");
  await expect(page.getByRole("heading", { name: "Aion Agent" })).toBeVisible();
  await expect(page.getByText("Microsoft Foundry agent not connected")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-agent-workspace.png"), fullPage: true });
  await page.getByLabel("Scenario").selectOption("horizon_metric");
  await page.getByRole("button", { name: "Run demonstration" }).click();
  await expect(page.getByText("not a Microsoft Foundry response")).toBeVisible();
  await expect(page.getByText("Verified").first()).toBeVisible();
  await page.getByText("Execution (").click();
  await expect(page.getByText("tool execution completed").first()).toBeVisible();
  await expect(page.getByText("evidence retrieved").first()).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-integration-demonstration.png"), fullPage: true });
  await page.reload();
  await page.getByRole("button", { name: /Integration demonstration|booking|Demonstrate/i }).first().click();
  await expect(page.getByText("not a Microsoft Foundry response")).toBeVisible();
  await page.goto("/w/retailsur/agent");
  await expect(page.getByRole("heading", { name: "Aion Agent" })).toBeVisible();
  await expect(page.getByText("not a Microsoft Foundry response")).toHaveCount(0);
  await expect(page.getByText("Microsoft Foundry agent not connected")).toBeVisible();
  await page.getByLabel("Scenario").selectOption("provider_unavailable");
  await page.getByRole("button", { name: "Run demonstration" }).click();
  await expect(page.getByRole("status")).toContainText("controlled provider-unavailable");
});
