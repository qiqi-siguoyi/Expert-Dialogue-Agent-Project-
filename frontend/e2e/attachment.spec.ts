import { expect, test } from "@playwright/test";

test("markdown upload produces citations that survive reload", async ({
  page,
}) => {
  const email = `e2e-doc-${Date.now()}@example.com`;
  await page.goto("/login");
  await page.getByRole("button", { name: "注册" }).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("昵称").fill("文档用户");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "创建账号" }).click();

  await page.getByRole("button", { name: "新建对话" }).click();
  await expect(page).toHaveURL(/\/c\/[^/]+$/);
  await page.locator('input[type="file"]').setInputFiles({
    name: "project.md",
    mimeType: "text/markdown",
    buffer: Buffer.from("项目代号是北极星，负责人是林然。"),
  });

  const attachment = page
    .locator(".attachment-chip")
    .filter({ hasText: "project.md" });
  await expect(attachment).toContainText("可提问");

  await page.getByLabel("向 Agent 提问").fill("北极星项目代号是什么？");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(page.getByText("这是本地演示回复。")).toBeVisible();

  const citation = page
    .locator(".citation-card")
    .filter({ hasText: "project.md" });
  await expect(citation).toBeVisible();
  await citation.locator("summary").click();
  await expect(
    citation.getByText("项目代号是北极星，负责人是林然。"),
  ).toBeVisible();

  await page.reload();
  await expect(
    page.locator(".attachment-chip").filter({ hasText: "project.md" }),
  ).toContainText("可提问");
  await expect(
    page.locator(".citation-card").filter({ hasText: "project.md" }),
  ).toBeVisible();
});
