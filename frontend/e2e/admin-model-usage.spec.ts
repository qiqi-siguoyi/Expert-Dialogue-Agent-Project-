import { expect, test } from "@playwright/test";

test("admin model, usage and runtime settings are visible", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByLabel("邮箱").fill("root@example.com");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.goto("/admin/model");
  await expect(
    page.getByRole("heading", { name: "模型与凭据" }),
  ).toBeVisible();
  await expect(page.getByText("4.1flash").first()).toBeVisible();

  await page.goto("/admin/usage");
  await expect(
    page.getByRole("heading", { name: "模型用量" }),
  ).toBeVisible();
  await expect(page.getByText("总 Tokens")).toBeVisible();

  await page.goto("/admin/settings");
  await expect(
    page.getByRole("heading", { name: "额度与记忆" }),
  ).toBeVisible();
  await expect(page.getByLabel("新会话默认额度")).toHaveValue("500000");
});
