const { test, expect } = require('@playwright/test');

const API = 'http://127.0.0.1:8001';

test('ST05 - Community verification with supporting evidence', async ({ page, request }) => {

  const unique = Date.now();
  const description = `Community verification test incident ${unique}`;

  let reporter;
  let voter;
  let reportId;

  await test.step('Create reporter and community voter', async () => {

    async function register(name) {

      const response = await request.post(`${API}/auth/register`, {
        data: {
          full_name: name,
          email: `${name.toLowerCase()}${unique}@example.com`,
          password: 'TestPassword123!'
        }
      });

      expect(response.status()).toBe(201);

      return response.json();
    }

    reporter = await register('Reporter');
    voter = await register('Voter');

  });

  await test.step('Create a report for verification', async () => {

    const response = await request.post(`${API}/reports`, {
      headers: {
        Authorization: `Bearer ${reporter.access_token}`
      },
      data: {
        scam_type: 'Fake online shopping / E-commerce',
        platform: 'Facebook',
        description: description,
        suspicious_identifier: `seller-${unique}`,
        amount_bdt: 1500,
        evidence_files: [],
        share_evidence: false
      }
    });

    expect(response.status()).toBe(201);

    const data = await response.json();

    reportId = data.report.id;

    expect(data.report.status).toBe('Unverified');

  });

  await test.step('Open community page as another user', async () => {

    await page.addInitScript(({ token, user }) => {
      sessionStorage.setItem('access_token', token);
      sessionStorage.setItem('user', JSON.stringify(user));
    }, {
      token: voter.access_token,
      user: voter.user
    });

    await page.goto('/community');

  });

  const card = page.locator('article').filter({
    hasText: description
  });

  await expect(card).toBeVisible();

  const credibleButton = card.getByRole('button', {
    name: /Credible/i
  });

  await test.step('Reject voting without evidence', async () => {

    await credibleButton.click();

    await expect(
      card.getByText('Please attach supporting evidence before voting.')
    ).toBeVisible();

  });

  await test.step('Upload supporting evidence', async () => {

    const image = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
      'base64'
    );

    await card.locator('input[type="file"]').setInputFiles({
      name: 'test-evidence.png',
      mimeType: 'image/png',
      buffer: image
    });

    await expect(
      card.getByText('1 file(s) selected')
    ).toBeVisible();

  });

  await test.step('Submit credible vote', async () => {

    const responsePromise = page.waitForResponse(
      res => res.url() === `${API}/reports/${reportId}/vote` &&
      res.request().method() === 'POST'
    );

    await credibleButton.click();

    const response = await responsePromise;

    expect(response.status()).toBe(201);

    await expect(
      card.getByText('Your evidence-backed vote has been recorded.')
    ).toBeVisible();

  });

  await test.step('Verify updated community vote count', async () => {

    const response = await request.get(
      `${API}/reports/${reportId}/votes`
    );

    expect(response.status()).toBe(200);

    const data = await response.json();

    expect(data.credible_votes).toBe(1);
    expect(data.suspicious_votes).toBe(0);
    expect(data.total_votes).toBe(1);

    await expect(
      card.getByText(/Total community votes:\s*1/)
    ).toBeVisible();

  });

});
