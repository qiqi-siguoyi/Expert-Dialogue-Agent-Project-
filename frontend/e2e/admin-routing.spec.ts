import { expect, test } from "@playwright/test";

test("admin deep link returns to admin after login", async ({ page }) => {
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/login\?redirect=(%2F|\/)admin$/);
  await expect(
    page.getByRole("heading", { name: "管理员登录" }),
  ).toBeVisible();

  await page.getByLabel("邮箱").fill("root@example.com");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();

  await expect(page).toHaveURL(/\/admin$/);
  await expect(
    page.getByRole("heading", {
      name: "草原上的秩序，一目了然",
    }),
  ).toBeVisible();
});
