import { expect, test } from "@playwright/test";

test("register, stream a reply, and recover history", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);

  await page.getByRole("button", { name: "注册" }).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("昵称").fill("测试用户");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "创建账号" }).click();

  await expect(page.getByText("今天有什么可以帮你？")).toBeVisible();
  await page.getByLabel("向 Agent 提问").fill("你好");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(page.getByText("这是本地演示回复。")).toBeVisible();

  await page.reload();
  await expect(
    page.locator(".user-message-text").filter({ hasText: "你好" }),
  ).toBeVisible();
  await expect(page.getByText("这是本地演示回复。")).toBeVisible();
});
