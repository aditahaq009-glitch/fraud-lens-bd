const { test, expect } = require('@playwright/test');

const API = 'http://127.0.0.1:8001';

test('ST06 - Prevent unauthorized moderation', async ({ page, request }) => {

  let user;
  let reportId;

  await test.step('Register a regular user', async () => {

    const response = await request.post(`${API}/auth/register`, {
      data: {
        full_name: 'Regular User',
        email: `regular${Date.now()}@example.com`,
        password: 'TestPassword123!'
      }
    });

    expect(response.status()).toBe(201);

    user = await response.json();

    expect(user.user.role).toBe('user');

  });

  await test.step('Create an unverified test report', async () => {

    const response = await request.post(`${API}/reports`, {
      headers: {
        Authorization: `Bearer ${user.access_token}`
      },
      data: {
        scam_type: 'Phishing / Suspicious links',
        platform: 'Facebook',
        description: 'Test report for unauthorized moderation prevention.',
        evidence_files: [],
        share_evidence: false
      }
    });

    expect(response.status()).toBe(201);

    const data = await response.json();

    reportId = data.report.id;

    expect(data.report.status).toBe('Unverified');

  });

  await test.step('Prevent access to moderator dashboard', async () => {

    await page.addInitScript(({ token, account }) => {

      sessionStorage.setItem('access_token', token);
      sessionStorage.setItem('user', JSON.stringify(account));

    }, {
      token: user.access_token,
      account: user.user
    });

    const responsePromise = page.waitForResponse(
      res => res.url() === `${API}/moderation/reports` &&
      res.request().method() === 'GET'
    );

    await page.goto('/moderation');

    const response = await responsePromise;

    expect(response.status()).toBe(403);

    await expect(
      page.getByRole('button', { name: 'Verify report' })
    ).toHaveCount(0);

  });

  await test.step('Reject direct moderation API request', async () => {

    const response = await request.post(
      `${API}/moderation/reports/${reportId}/decision`,
      {
        headers: {
          Authorization: `Bearer ${user.access_token}`
        },
        data: {
          new_status: 'Verified',
          reason: 'Unauthorized moderation test attempt'
        }
      }
    );

    expect(response.status()).toBe(403);

    const data = await response.json();

    expect(data.detail).toBe('Moderator access required.');

  });

  await test.step('Confirm report status remains unchanged', async () => {

    const response = await request.get(`${API}/reports`);

    expect(response.status()).toBe(200);

    const data = await response.json();

    const report = data.reports.find(
      item => item.id === reportId
    );

    expect(report).toBeDefined();
    expect(report.status).toBe('Unverified');

  });

});
