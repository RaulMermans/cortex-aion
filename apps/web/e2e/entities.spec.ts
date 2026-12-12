import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function evidencePath(name: string) {
  const file = resolve(__dirname, "../../../evidence/sprint-06", name);
  mkdirSync(dirname(file), { recursive: true });
  return file;
}

test("Horizon guests, record profile, related booking and property", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/customers");
  await expect(page.getByRole("heading", { name: "Entities" })).toBeVisible();
  await page.getByRole("button", { name: "Guests" }).click();
  await expect(page.getByRole("heading", { name: "Guests" })).toBeVisible();
  await expect(page.getByText("24 matching")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-entities.png"), fullPage: true });
  await page.getByRole("link", { name: "G-0001" }).click();
  await expect(page.getByRole("heading", { name: "G-0001" })).toBeVisible();
  await expect(page.getByText("Contextual intelligence")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-guest.png"), fullPage: true });
  await page.getByRole("button", { name: "Open related Booking" }).click();
  await expect(page.getByRole("link", { name: /B-/ }).first()).toBeVisible();
  await page.getByRole("link", { name: /B-/ }).first().click();
  await expect(page.getByText("Booking", { exact: false }).first()).toBeVisible();
  await page.getByRole("button", { name: "Open related Property" }).click();
  await expect(page.getByText("Horizon Madrid Centro")).toBeVisible();
  await page.screenshot({ path: evidencePath("ui-horizon-related.png"), fullPage: true });
});

test("saved segment, object search, record URL and RetailSur unavailable", async ({ page }) => {
  await page.goto("/w/horizon-hospitality/customers/guest");
  await expect(page.getByRole("heading", { name: "Guests" })).toBeVisible();
  await page.getByLabel("Filter property").selectOption({ label: "Country" });
  await page.getByLabel("Filter value").fill("ES");
  await page.getByRole("button", { name: "Apply" }).click();
  await page.getByLabel("Segment name").fill("Spain guests");
  await page.getByRole("button", { name: "Save segment" }).click();
  await expect(page.getByRole("button", { name: "Spain guests", exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Spain guests", exact: true })).toBeVisible();
  await page.goto("/w/horizon-hospitality/customers/guest/G-0002");
  await expect(page.getByRole("heading", { name: "G-0002" })).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/customers\/guest\/G-0002/);
  await expect(page.getByRole("heading", { name: "G-0002" })).toBeVisible();
  await page.goto("/w/retailsur/customers");
  await expect(page.getByRole("heading", { name: "Entities" })).toBeVisible();
  await page.getByRole("button", { name: "Customers", exact: true }).click();
  await expect(page.getByText("registered not connected")).toBeVisible();
  await expect(page.getByText("G-0001")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Spain guests", exact: true })).toHaveCount(0);
});
