import { expect, test } from "@playwright/test";

test("admin approves a pending registration", async ({ page, request }) => {
  const email = `pending-${Date.now()}@example.com`;
  const registered = await request.post("/api/auth/register", {
    data: {
      email,
      display_name: "Pending",
      password: "correct-horse-battery",
    },
  });
  expect(registered.ok()).toBeTruthy();

  await page.goto("/login");
  await page.getByLabel("邮箱").fill("root@example.com");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/admin/registrations");
  await expect(page.getByText(email)).toBeVisible();
  await page
    .getByRole("row", { name: new RegExp(email) })
    .getByRole("button", { name: "批准" })
    .click();
  await expect(
    page.getByText("操作已记录到审计日志。"),
  ).toBeVisible();
  await expect(
    page
      .getByRole("row", { name: new RegExp(email) })
      .getByText("已启用"),
  ).toBeVisible();
});
