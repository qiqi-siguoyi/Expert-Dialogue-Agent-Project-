import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("mobile navigation and composer are usable", async ({
  page,
  request,
}) => {
  const email = `mobile-${Date.now()}@example.com`;
  const registered = await request.post("/api/auth/register", {
    data: {
      email,
      display_name: "移动用户",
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

  await expect(page.getByLabel("向 Agent 提问")).toBeVisible();
  await page.getByRole("button", { name: "打开侧栏" }).click();
  await expect(page.getByRole("navigation")).toBeVisible();
  await expect(page.getByRole("button", { name: "关闭侧栏" })).toBeVisible();
});
