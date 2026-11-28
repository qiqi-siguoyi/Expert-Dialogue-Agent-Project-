import { expect, test } from "@playwright/test";

test("approved user can stream a reply and recover history", async ({
  page,
  request,
}) => {
  const email = `e2e-${Date.now()}@example.com`;
  const registered = await request.post("/api/auth/register", {
    data: {
      email,
      display_name: "测试用户",
      password: "correct-horse-battery",
    },
  });
  const userId = (await registered.json()).id as string;
  await request.post("/api/auth/login", {
    data: { email: "root@example.com", password: "correct-horse-battery" },
  });
  await request.post(`/api/admin/users/${userId}/approve`);
  await request.post("/api/auth/logout");

  await page.goto("/login");
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();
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
