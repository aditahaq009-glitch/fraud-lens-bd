const { test, expect } = require('@playwright/test');

test('ST01 - Login page displays required fields', async ({ page }) => {
  await page.goto('/login');

  await expect(page.locator('input[type="email"]')).toBeVisible();

  await expect(page.locator('input[type="password"]')).toBeVisible();

  await expect(page.locator('button[type="submit"]')).toBeVisible();
});

test('ST02 - Reject invalid login credentials', async ({ page }) => {

  await page.goto('/login');

  await page.locator('input[type="email"]')
    .fill('missing-user@example.com');

  await page.locator('input[type="password"]')
    .fill('WrongPassword123!');

  const responsePromise = page.waitForResponse(
    response =>
      response.url().endsWith('/auth/login') &&
      response.request().method() === 'POST'
  );

  await page.locator('button[type="submit"]').click();

  const response = await responsePromise;

  expect(response.status()).toBe(401);

  await expect(
    page.getByText('Incorrect email or password.')
  ).toBeVisible();

  await expect(page).toHaveURL(/\/login$/);

});
