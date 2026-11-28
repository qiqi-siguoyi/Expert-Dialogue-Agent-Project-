import { expect, test } from "@playwright/test";

test("assigned expert agent is selectable for a new conversation", async ({
  page,
}) => {
  const stamp = Date.now();
  const writerEmail = `writer-${stamp}@example.com`;

  await page.goto("/login");
  await page.getByLabel("邮箱").fill("root@example.com");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();

  const registered = await page.request.post("/api/auth/register", {
    data: {
      email: writerEmail,
      display_name: "Writer",
      password: "correct-horse-battery",
    },
  });
  expect(registered.ok()).toBeTruthy();
  const userId = (await registered.json()).id as string;
  const approved = await page.request.post(
    `/api/admin/users/${userId}/approve`,
  );
  expect(approved.ok()).toBeTruthy();

  await page.goto("/admin/agents");
  await page.getByRole("button", { name: "新建专家 Agent" }).click();
  await page.getByLabel("名称").fill(`文案专家-${stamp}`);
  await page.getByLabel("系统提示词").fill("你是文案专家。");
  await page.getByRole("button", { name: "保存并启用" }).click();
  const agentRow = page.locator(".agent-admin-card", {
    hasText: `文案专家-${stamp}`,
  });
  await agentRow.getByRole("button", { name: "分配用户" }).click();
  await page.getByLabel(writerEmail).check();
  await page.getByRole("button", { name: "确认分配" }).click();

  await page.getByRole("button", { name: "退出登录" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel("邮箱").fill(writerEmail);
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();
  await page
    .getByRole("combobox", { name: "选择 Agent" })
    .selectOption({ label: `文案专家-${stamp}` });
  await page.getByRole("button", { name: "新建对话" }).click();
  await expect(
    page.locator(".topbar-brand").getByText(`文案专家-${stamp}`),
  ).toBeVisible();
});
