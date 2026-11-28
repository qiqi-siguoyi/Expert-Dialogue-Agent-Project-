import { expect, test } from "@playwright/test";

for (const theme of ["light", "dark"] as const) {
  test(`XIAOWEI auth scenery renders in ${theme}`, async ({ page }) => {
    await page.goto("/login");
    await page.evaluate((value) => {
      document.documentElement.dataset.theme = value;
    }, theme);
    await page.waitForTimeout(250);
    await expect(
      page.getByRole("heading", { name: "欢迎回来" }),
    ).toBeVisible();
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth >
        document.documentElement.clientWidth,
    );
    expect(overflow).toBe(false);
    await page.screenshot({
      path: `../docs/screenshots/xiaowei-auth-${theme}.png`,
      fullPage: true,
    });
  });
}
