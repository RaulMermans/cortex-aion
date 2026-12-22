import { expect, test } from "@playwright/test";

const W = "/w/horizon-hospitality";

test("a visitor follows an unusual figure to a governed decision and a report", async ({ page }) => {
  const refused: string[] = [];
  page.on("response", (reply) => {
    if (reply.status() >= 400) refused.push(`${reply.status()} ${reply.url()}`);
  });
  await page.goto("/");
  await expect(page.getByText(/synthetic/i).first()).toBeVisible();
  await page.getByRole("link", { name: /Investigate an unusual/ }).click();
  await page.waitForURL(/intelligence/);

  // Aion shows evidence calculated now, and says that no model is answering.
  await page.getByRole("button", { name: "Explain with Aion" }).first().click();
  const aion = page.getByLabel("Aion panel", { exact: true });
  await expect(aion.getByTestId("demo-evidence").locator("dd").first()).toBeVisible();
  await expect(aion.getByText(/recorded|no live model|not live/i).first()).toBeVisible();
  await expect(aion.getByRole("button", { name: "Send" })).toHaveCount(0);
  await aion.getByRole("button", { name: "Add to investigation" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Attach evidence" }).click();
  await page.getByRole("link", { name: "Open investigation" }).click();
  await page.waitForURL(/investigations\/.+/);

  await page.goto("/");
  await page.getByRole("link", { name: /Preview a governed/ }).click();
  await page.getByLabel("Decision rationale").fill("Checked the evidence.");
  await page.getByRole("button", { name: "Approve" }).click();
  await page.getByRole("button", { name: "Record follow-up" }).click();
  await expect(page.getByText("Local follow-up recorded")).toBeVisible();

  await page.goto(`${W}/overview`);
  await page.getByRole("button", { name: "Create report" }).click();
  await page.waitForURL(/report/);
  await expect(page.getByText(/not real business results/i).first()).toBeVisible();
  expect(refused).toEqual([]);
});

test("private areas stay closed, visitors are separate, and starting over works", async ({ browser, page }) => {
  await page.goto(`${W}/data/hub`);
  await expect(page.getByRole("heading", { name: /is not part of this demonstration/ })).toBeVisible();
  for (const path of ["connections", "datasets", "agent/conversations"]) {
    const id = "00000000-0000-0000-0000-000000000000";
    expect((await page.request.get(`/cortex/api/v1/workspaces/${id}/${path}`)).status()).toBe(403);
  }

  const cases = async (target: typeof page) => {
    const { id } = await (await target.request.get("/cortex/api/v1/workspaces/slug/horizon-hospitality")).json();
    const list = await (await target.request.get(`/cortex/api/v1/workspaces/${id}/investigations`)).json();
    return { id, titles: list.investigations.map((item: { title: string }) => item.title) as string[] };
  };
  const { id, titles } = await cases(page);
  const made = await page.request.post(`/cortex/api/v1/workspaces/${id}/investigations`, { data: { title: "Only my case" } });
  expect(made.status()).toBe(201);
  const other = await browser.newContext({ baseURL: "http://127.0.0.1:3100" });
  expect((await cases(await other.newPage())).titles).toEqual(titles);
  await other.close();

  await page.goto(`${W}/investigations`);
  await expect(page.getByText("Only my case").first()).toBeVisible();
  await page.getByRole("button", { name: "Start over" }).click();
  await page.getByRole("button", { name: "Delete and start over" }).click();
  await page.waitForURL("http://127.0.0.1:3100/");
  expect((await cases(page)).titles).toEqual(titles);
});
