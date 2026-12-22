import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const base = "/w/horizon-hospitality";

test("an observation goes from the command center to Aion, an investigation and a proposal", async ({ page }) => {
  await page.goto(`${base}/overview`);
  await page.getByLabel("Period").selectOption("91d");
  await expect(page.getByText("30 Jan 2025 to 30 Apr 2025", { exact: false }).first()).toBeVisible();
  await page.getByLabel("Period").selectOption("28d");
  await expect(page.getByText("3 Apr 2025 to 30 Apr 2025", { exact: false }).first()).toBeVisible();
  const turns: unknown[] = [];
  page.on("request", (request) => request.url().includes("/turns") && request.method() === "POST" && turns.push(request.postDataJSON()));

  // The chart works from the keyboard: the last recorded days are read, then one is chosen.
  const chart = page.getByRole("application", { name: "Room revenue over time" });
  await chart.focus();
  await chart.press("ArrowRight");
  await chart.press("Enter");
  await expect(page.getByText("Thu, 3 Apr 2025").first()).toBeVisible();
  await page.getByRole("button", { name: "Explain with Aion" }).first().click();
  const panel = page.getByRole("complementary", { name: "Aion panel" });
  await expect(panel.getByText("Room revenue, Thu, 3 Apr 2025", { exact: false }).first()).toBeVisible();
  expect(turns).toHaveLength(0);
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByRole("status")).toContainText("Microsoft Foundry agent not connected");
  expect(turns).toHaveLength(1);
  expect(JSON.stringify(turns[0])).toContain('"point_key":"2025-04-03"');
  await panel.getByRole("button", { name: "Close Aion panel" }).click();

  await page.getByRole("button", { name: /Valencia Garden: unusually low/ }).click();
  await page.getByRole("button", { name: "Add to investigation" }).last().click();
  await page.getByRole("button", { name: "Attach evidence" }).click();
  await page.getByRole("dialog").getByRole("link").first().click();
  await expect(page).toHaveURL(/\/investigations\//);
  await expect(page.getByRole("heading", { name: /^Review: Horizon Valencia Garden: unusually low/ })).toBeVisible();
  await page.getByRole("button", { name: "Propose follow-up" }).click();
  await page.getByRole("button", { name: "Create proposal" }).click();
  await page.getByRole("link", { name: "Open in Approvals" }).click();
  const proposal = page.getByRole("complementary", { name: "Proposal detail" });
  await proposal.getByRole("button", { name: "Validate" }).click();
  await proposal.getByRole("button", { name: "Submit" }).click();
  await expect(proposal).toContainText("pending approval");
  await expect(proposal.getByRole("button", { name: "Approve" })).toBeVisible();
});

test("statistics, relationship and filters explain a metric without leaving the page", async ({ page }) => {
  await page.goto(`${base}/intelligence`);
  await expect(page.getByLabel("Result").getByText("€4,368,323")).toBeVisible();
  await page.getByRole("tab", { name: "Statistics" }).click();
  await expect(page.getByText("Summary of 90 daily values")).toBeVisible();
  await page.getByRole("tab", { name: "Relationship" }).click();
  await page.getByLabel("Second metric").selectOption({ label: "Average occupancy" });
  await page.getByRole("button", { name: "Calculate relationship" }).click();
  await expect(page.getByText("A correlation does not show that one metric causes the other.")).toBeVisible();
  await page.getByLabel("Period").selectOption("364d");
  await expect(page.getByText("No comparison. The data begins on 1 Apr 2024", { exact: false })).toBeVisible();
  // The address holds the analysis, so a reload or a shared link shows the same one.
  await page.reload();
  await expect(page.getByLabel("Period")).toHaveValue("364d");
});

test("a report exports its numbers with sources, and RetailSur shows limits instead of numbers", async ({ page }) => {
  await page.goto(`${base}/overview`);
  await page.getByRole("button", { name: "Create report" }).click();
  const report = page.getByRole("article");
  await expect(report.getByText("€1,476,670").first()).toBeVisible();
  await expect(report.getByText("These are not real business results.", { exact: false })).toBeVisible();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export Markdown" }).click()]);
  const text = readFileSync(await file.path(), "utf8");
  for (const part of ["Room revenue by property", "Evidence:", "Limits:", "not real business results"]) expect(text).toContain(part);

  await page.goto("/w/retailsur/overview");
  await expect(page.getByRole("heading", { name: "No business results yet" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Create report" })).toHaveCount(0);
  await expect(page.getByRole("application")).toHaveCount(0);
  await expect(page.getByText("€", { exact: false })).toHaveCount(0);
});
