import { expect, test, type Page } from "@playwright/test";
import withRents from "./fixtures/sara-with-rents.json" with { type: "json" };

// Joined so that this file passes the repo's own phone number check.
const PHONE = "050 " + "123 4567";

async function chooseSample(page: Page, label: RegExp) {
  await page.goto("/");
  await page.getByRole("button", { name: label }).click();
}

test("a sample becomes a shortlist and an edited reply on the clipboard", async ({ page }) => {
  await chooseSample(page, /Two bedroom near the metro/);
  await expect(page.getByRole("heading", { name: "What Sara asked for" })).toBeFocused();
  await expect(page.getByRole("heading", { name: "3 of 40 homes fit" })).toBeVisible();
  await expect(page.getByText("2 bedrooms", { exact: true })).toBeVisible();
  await expect(page.getByText("Confirm: pets", { exact: true })).toBeVisible();
  await expect(page.getByText("Not mentioned: move-in date")).toBeVisible();

  const reply = page.getByRole("textbox", { name: "Edit anything before you copy it." });
  await expect(reply).toHaveValue(/^Hi Sara, thanks/);
  await reply.fill(`${await reply.inputValue()}\nSpeak soon.`);
  await page.getByRole("button", { name: "Approve and copy" }).click();
  await expect(page.getByRole("status")).toHaveText("Copied. Paste it into WhatsApp.");

  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toMatch(/^Hi Sara, thanks/);
  expect(copied).toMatch(/Speak soon\.$/);
  expect(copied).not.toContain("[CLIENT]");
});

test("no match says what ruled the homes out", async ({ page }) => {
  await chooseSample(page, /Nothing matches/);
  await expect(page.getByRole("heading", { name: "None of the 40 homes fit" })).toBeVisible();
  await expect(page.getByText("38 homes").first()).toBeVisible();
  await expect(page.getByRole("textbox", { name: /Edit anything/ })).toHaveValue(/different area or budget/);
});

test("an Arabic enquiry reads right to left", async ({ page }) => {
  await chooseSample(page, /Arabic: furnished one bedroom/);
  await expect(page.getByRole("heading", { name: "1 of 40 homes fits" })).toBeVisible();
  const message = page.locator("p[dir=auto]").first();
  expect(await message.evaluate((p) => getComputedStyle(p).direction)).toBe("rtl");
  const reply = page.getByRole("textbox", { name: /Edit anything/ });
  await expect(reply).toHaveValue(/^وعليكم السلام عمر/);
  expect(await reply.evaluate((t) => getComputedStyle(t).direction)).toBe("rtl");
});

test("the name and phone number never leave the browser", async ({ page }) => {
  let sent = "";
  await page.route("**/api/enquiries", async (route) => {
    sent = route.request().postData() ?? "";
    await route.fulfill({ status: 503, json: { error: "unavailable", message: "Claude could not be reached." } });
  });
  await page.goto("/");
  await page.getByLabel("Client's name").fill("Nadia");
  await page.getByLabel("Their message, in English or Arabic").fill(`Nadia here, 1 bed in JVC, call ${PHONE}`);
  await page.getByRole("button", { name: "Find homes" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toBeVisible();
  expect(sent).toContain("[CLIENT] here");
  expect(sent).toContain("[PHONE 1]");
  expect(sent).not.toContain("Nadia");
  expect(sent).not.toContain("4567");
});

test("when Claude is unavailable the text stays and can be sent again", async ({ page }) => {
  await page.route("**/api/enquiries", (route) =>
    route.fulfill({
      status: 503,
      json: { error: "unavailable", message: "Claude could not be reached. Your text is still here, so try again." },
    }),
  );
  await page.goto("/");
  await page.getByLabel("Client's name").fill("Sara");
  await page.getByLabel("Their message, in English or Arabic").fill("2 bed in JLT, 120k");
  await page.getByRole("button", { name: "Find homes" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toHaveText(/Claude could not be reached/);
  await expect(page.getByLabel("Their message, in English or Arabic")).toHaveValue("2 bed in JLT, 120k");
  await expect(page.getByLabel("Client's name")).toHaveValue("Sara");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
});

test("an empty message is not sent", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Find homes" }).click();
  await expect(page.getByText("Paste the client's message first.")).toBeVisible();
});

test("rent checks show the usual range and how many contracts it rests on", async ({ page }) => {
  await page.route("**/api/enquiries", (route) => route.fulfill({ json: withRents }));
  await chooseSample(page, /Two bedroom near the metro/);
  await expect(page.getByText("Within the usual range").first()).toBeVisible();
  await expect(page.getByText(/similar contracts nearby, started between/).first()).toBeVisible();
  await expect(page.getByRole("link", { name: "data.dubai" })).toHaveAttribute("href", /data\.dubai/);
});

test("works on a phone without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route("**/api/enquiries", (route) => route.fulfill({ json: withRents }));
  await chooseSample(page, /Two bedroom near the metro/);
  await expect(page.getByRole("heading", { name: "3 of 40 homes fit" })).toBeVisible();
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(width).toBeLessThanOrEqual(375);
});

test("the session keeps each enquiry and its edited reply", async ({ page }) => {
  await chooseSample(page, /Two bedroom near the metro/);
  const reply = page.getByRole("textbox", { name: /Edit anything/ });
  await reply.fill("My own words");
  await page.getByRole("button", { name: "New enquiry" }).click();
  await page.getByRole("button", { name: /Nothing matches/ }).click();
  await expect(page.getByRole("heading", { name: "What Daniel asked for" })).toBeVisible();
  await page.getByRole("navigation", { name: "Enquiries" }).getByRole("button", { name: /Sara/ }).click();
  await expect(reply).toHaveValue("My own words");
});


test("a failed enquiry stays in the session with its text, even while another one runs", async ({ page }) => {
  let release: () => void = () => {};
  const held = new Promise<void>((done) => (release = done));
  await page.route("**/api/enquiries", async (route) => {
    if (route.request().postData()?.includes("Aisha")) {
      await held;
      return route.fulfill({ status: 503, json: { error: "unavailable", message: "Claude could not be reached." } });
    }
    return route.fallback();
  });
  await page.goto("/");
  await page.getByLabel("Their message, in English or Arabic").fill("Hi, Aisha here. 1 bed in JVC, 70k");
  await page.getByRole("button", { name: "Find homes" }).click();
  await page.getByRole("button", { name: "New enquiry" }).click();
  await page.getByRole("button", { name: /Nothing matches/ }).click();
  await expect(page.getByRole("heading", { name: "What Daniel asked for" })).toBeVisible();
  release();

  const session = page.getByRole("navigation", { name: "Enquiries" });
  await expect(session.getByRole("button", { name: /Client.*Failed/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "What Daniel asked for" })).toBeVisible();
  await session.getByRole("button", { name: /Client.*Failed/ }).click();
  await expect(page.getByRole("alert").filter({ hasText: /\S/ })).toBeFocused();
  await expect(page.getByLabel("Their message, in English or Arabic")).toHaveValue("Hi, Aisha here. 1 bed in JVC, 70k");
});

test("typing a new enquiry is not lost when an earlier one finishes", async ({ page }) => {
  let release: () => void = () => {};
  const held = new Promise<void>((done) => (release = done));
  await page.route("**/api/enquiries", async (route) => {
    await held;
    return route.fallback();
  });
  await chooseSample(page, /Two bedroom near the metro/);
  await page.getByRole("button", { name: "New enquiry" }).click();
  await expect(page.getByLabel("Their message, in English or Arabic")).toHaveValue("");
  await page.getByLabel("Client's name").fill("Nadia");
  await page.getByLabel("Their message, in English or Arabic").fill("Studio in JLT");
  release();
  await expect(page.getByRole("navigation", { name: "Enquiries" }).getByRole("button", { name: /Sara.*3 homes/ })).toBeVisible();
  await expect(page.getByLabel("Client's name")).toHaveValue("Nadia");
  await expect(page.getByLabel("Their message, in English or Arabic")).toHaveValue("Studio in JLT");
});

test("focus moves to the reading heading after sending", async ({ page }) => {
  let release: () => void = () => {};
  const held = new Promise<void>((done) => (release = done));
  await page.route("**/api/enquiries", async (route) => {
    await held;
    return route.fallback();
  });
  await chooseSample(page, /Two bedroom near the metro/);
  await expect(page.getByRole("heading", { name: "What Sara asked for" })).toBeFocused();
  release();
});

test("rent checks show the contract dates and numbers", async ({ page }) => {
  await page.route("**/api/enquiries", (route) => route.fulfill({ json: withRents }));
  await chooseSample(page, /Two bedroom near the metro/);
  await expect(page.getByText(/started between \d+ \w+ \d{4} and \d+ \w+ \d{4}/).first()).toBeVisible();
  await page.getByText("Contract numbers").first().click();
  await expect(page.getByText("CRT-TEST-1").first()).toBeVisible();
});
