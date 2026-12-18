const { test, expect } = require('@playwright/test');

test('ST03 - User registration, login and logout', async ({ page }) => {

  const email = `testuser${Date.now()}@example.com`;
  const password = 'TestPassword123!';
  const name = 'Test User';

  await test.step('Register a new user', async () => {

    await page.goto('/signup');

    await page.getByPlaceholder('Your full name').fill(name);
    await page.getByPlaceholder('you@example.com').fill(email);
    await page.getByPlaceholder('At least 8 characters').fill(password);

    const response = page.waitForResponse(
      res => res.url().endsWith('/auth/register') &&
      res.request().method() === 'POST'
    );

    await page.locator('button[type="submit"]:visible').click();

    expect((await response).status()).toBe(201);

    await expect(page).toHaveURL(/\/login\?registered=true/);

  });

  await test.step('Login with registered credentials', async () => {

    await page.goto('/login');

    await page.locator('input[type="email"]:visible').fill(email);

    await page.locator('input[type="password"]:visible').fill(password);

    const response = page.waitForResponse(
      res => res.url().endsWith('/auth/login') &&
      res.request().method() === 'POST'
    );

    await page.locator('button[type="submit"]:visible').click();

    expect((await response).status()).toBe(200);

    await expect(page).toHaveURL('http://localhost:3000/');

    await expect(
      page.getByRole('link', { name: 'Hi, Test User' })
    ).toBeVisible();

  });

  await test.step('Logout and verify session removal', async () => {

    await page.getByRole('button', { name: 'Log out' }).click();

    await expect(
      page.getByRole('button', { name: 'Log out' })
    ).not.toBeVisible();

    await expect.poll(async () =>
      page.evaluate(() => sessionStorage.getItem('access_token'))
    ).toBeNull();

  });

});
