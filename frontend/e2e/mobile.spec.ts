import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("mobile navigation and composer are usable", async ({ page }) => {
  const email = `mobile-${Date.now()}@example.com`;
  await page.goto("/login");
  await page.getByRole("button", { name: "注册" }).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("昵称").fill("移动用户");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "创建账号" }).click();

  await expect(page.getByLabel("向 Agent 提问")).toBeVisible();
  await page.getByRole("button", { name: "打开侧栏" }).click();
  await expect(page.getByRole("navigation")).toBeVisible();
  await expect(page.getByRole("button", { name: "关闭侧栏" })).toBeVisible();
});
