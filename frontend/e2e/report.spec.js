const { test, expect } = require('@playwright/test');

const API = 'http://127.0.0.1:8001';

test('ST04 - Submit fraud report and verify database persistence', async ({ page, request }) => {

  let reportId;
  const identifier = `test-seller-${Date.now()}`;

  await test.step('Create authenticated test user', async () => {

    const response = await request.post(`${API}/auth/register`, {
      data: {
        full_name: 'Test Reporter',
        email: `reporter${Date.now()}@example.com`,
        password: 'TestPassword123!'
      }
    });

    expect(response.status()).toBe(201);

    const data = await response.json();

    await page.addInitScript(({ token, user }) => {
      sessionStorage.setItem('access_token', token);
      sessionStorage.setItem('user', JSON.stringify(user));
    }, {
      token: data.access_token,
      user: data.user
    });

  });

  await test.step('Fill incident report form', async () => {

    await page.goto('/report');

    await page.locator('[name="scam_type"]').selectOption({
      label: 'Fake online shopping / E-commerce'
    });

    await page.locator('[name="platform"]').selectOption({
      label: 'Facebook'
    });

    await page.locator('[name="suspicious_identifier"]')
      .fill(identifier);

    await page.locator('textarea[name="description"]')
      .fill('Test incident: Seller received advance payment but did not deliver the product.');

    await page.locator('[name="amount_bdt"]').fill('2500');

    await page.locator('input[type="checkbox"][required]').check();

  });

  await test.step('Submit report and verify success', async () => {

    const responsePromise = page.waitForResponse(
      res => res.url() === `${API}/reports` &&
      res.request().method() === 'POST'
    );

    await page.locator('button[type="submit"]').click();

    const response = await responsePromise;

    expect(response.status()).toBe(201);

    const data = await response.json();

    reportId = data.report.id;

    expect(reportId).toBeTruthy();
    expect(data.report.status).toBe('Unverified');
    expect(data.report.amount_bdt).toBe(2500);

    await expect(
      page.getByText('Report submitted successfully!')
    ).toBeVisible();

  });

  await test.step('Verify report persistence in database', async () => {

    const response = await request.get(`${API}/reports`);

    expect(response.status()).toBe(200);

    const data = await response.json();

    const savedReport = data.reports.find(
      report => report.id === reportId
    );

    expect(savedReport).toBeDefined();
    expect(savedReport.status).toBe('Unverified');
    expect(savedReport.platform).toBe('Facebook');
    expect(savedReport.suspicious_identifier).toBe(identifier);

  });

});

