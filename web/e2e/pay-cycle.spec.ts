import { expect, Page, test } from "@playwright/test";

const PASSWORD = "ShambaPay#2026";

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).not.toHaveURL(/\/login/);
}

async function signOut(page: Page) {
  await page.context().clearCookies();
  await page.evaluate(() => localStorage.clear());
}

test("accountant drafts a pay run, owner approves, M-Pesa pays, no token is readable by scripts", async ({ page }) => {
  await signIn(page, "accountant@demo.shambapay.test");

  // The session lives in httpOnly cookies only.
  const cookies = await page.context().cookies();
  expect(cookies.find((c) => c.name === "sp_access")?.httpOnly).toBe(true);
  expect(await page.evaluate(() => Object.keys(localStorage).filter((k) => /access|refresh/.test(k)))).toEqual([]);

  await expect(page.getByText("Next pay run", { exact: true })).toBeVisible();

  await page.goto("/payruns");
  await page.getByRole("button", { name: "New pay run" }).click();
  await page.getByRole("button", { name: "Create draft" }).click();
  await expect(page).toHaveURL(/\/payruns\/\d+$/);
  const runUrl = page.url();
  await expect(page.getByText("draft", { exact: true }).first()).toBeVisible();

  await signOut(page);
  await signIn(page, "owner@demo.shambapay.test");
  await page.goto(runUrl);
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("approved", { exact: true }).first()).toBeVisible();

  // The run cannot be sent until the M-Pesa float has been checked.
  await page.getByRole("button", { name: "Check float" }).click();
  await expect(page.getByText(/M-Pesa float \(B2C Utility Account\): KES/)).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Send M-Pesa payments" }).click();

  // The demo farmer on a phone ending 000 fails; everyone else is paid.
  await expect(page.getByText("partially failed", { exact: true }).first()).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("success", { exact: true }).first()).toBeVisible();
});

test("farmer portal switches to Kiswahili", async ({ page }) => {
  await page.goto("/portal/mavuno-fresh");
  await expect(page.getByRole("heading", { name: "Farmer statement" })).toBeVisible();
  await page.getByRole("button", { name: "Kiswahili" }).click();
  await expect(page.getByRole("heading", { name: "Taarifa ya mkulima" })).toBeVisible();
});
