const { test, expect } = require('@playwright/test');
const { execFileSync } = require('child_process');
const path = require('path');

const API = 'http://127.0.0.1:8001';

test.setTimeout(60000);

async function prepareReport(request) {

  const unique = Date.now();
  const password = 'TestPassword123!';

  async function register(name) {

    const email = `${name.toLowerCase()}${unique}@example.com`;

    const response = await request.post(`${API}/auth/register`, {
      data: {
        full_name: name,
        email,
        password
      }
    });

    expect(response.status()).toBe(201);

    return { ...(await response.json()), email };
  }

  const reporter = await register('Reporter');
  const voter1 = await register('VoterOne');
  const voter2 = await register('VoterTwo');
  const moderator = await register('Moderator');

  // Assign moderator role exclusively in the test database.

  const database = path.resolve(
    __dirname,
    '../../backend/playwright_test.db'
  );

  execFileSync('python', ['-c', `
import sqlite3
import sys
from pathlib import Path

db = Path(sys.argv[1])
assert db.name == "playwright_test.db"
assert db.is_file()

connection = sqlite3.connect(db)

cursor = connection.execute(
    "UPDATE users SET role = ? WHERE email = ?",
    ("moderator", sys.argv[2])
)

assert cursor.rowcount == 1

connection.commit()
connection.close()
`, database, moderator.email]);

  const login = await request.post(`${API}/auth/login`, {
    data: {
      email: moderator.email,
      password
    }
  });

  expect(login.status()).toBe(200);

  const mod = await login.json();

  expect(mod.user.role).toBe('moderator');

  async function uploadEvidence(account) {

    const image = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
      'base64'
    );

    const response = await request.post(`${API}/evidence/upload`, {
      headers: {
        Authorization: `Bearer ${account.access_token}`
      },
      multipart: {
        file: {
          name: 'evidence.png',
          mimeType: 'image/png',
          buffer: image
        }
      }
    });

    expect(response.ok()).toBeTruthy();

    return (await response.json()).filename;
  }

  const evidence = await uploadEvidence(reporter);

  const category = `Test Fraud ${unique}`;

  const response = await request.post(`${API}/reports`, {
    headers: {
      Authorization: `Bearer ${reporter.access_token}`
    },
    data: {
      scam_type: category,
      platform: 'Facebook',
      description: `Test moderation incident ${unique}`,
      suspicious_identifier: `seller-${unique}`,
      amount_bdt: 3000,
      evidence_files: [evidence],
      share_evidence: true
    }
  });

  expect(response.status()).toBe(201);

  const report = (await response.json()).report;

  expect(report.status).toBe('Unverified');

  for (const voter of [voter1, voter2]) {

    const file = await uploadEvidence(voter);

    const vote = await request.post(
      `${API}/reports/${report.id}/vote`,
      {
        headers: {
          Authorization: `Bearer ${voter.access_token}`
        },
        data: {
          vote_type: 'credible',
          evidence_files: [file]
        }
      }
    );

    expect(vote.status()).toBe(201);
  }

  const votes = await request.get(
    `${API}/reports/${report.id}/votes`
  );

  expect((await votes.json()).credible_votes).toBe(2);

  return { report, mod, reporter, category };
}

async function authenticate(page, account) {

  await page.addInitScript(({ token, user }) => {
    sessionStorage.setItem('access_token', token);
    sessionStorage.setItem('user', JSON.stringify(user));
  }, {
    token: account.access_token,
    user: account.user
  });
}

test('ST07 - Moderator verifies eligible report', async ({
  page, request
}) => {

  const { report, mod, category } = await test.step(
    'Prepare evidence and two credible votes',
    () => prepareReport(request)
  );

  await test.step('Open moderator dashboard', async () => {

    await authenticate(page, mod);

    await page.goto('/moderation');

    const reportButton = page.locator('button').filter({
      hasText: category
    });

    await expect(reportButton).toBeVisible();

    await reportButton.click();

    await expect(
      page.getByText(report.description, { exact: true })
    ).toBeVisible();

  });

  await test.step('Submit moderator verification decision', async () => {

    await page.getByPlaceholder(
      'Explain the evidence and justification behind your decision...'
    ).fill(
      'Test verification based on supporting evidence and two credible votes.'
    );

    page.once('dialog', dialog => dialog.accept());

    const responsePromise = page.waitForResponse(
      res => res.url() ===
        `${API}/moderation/reports/${report.id}/decision` &&
        res.request().method() === 'POST'
    );

    await page.getByRole('button', {
      name: 'Verify report',
      exact: true
    }).click();

    const response = await responsePromise;

    expect(response.status()).toBe(201);

    const decision = await response.json();

    expect(decision.previous_status).toBe('Unverified');
    expect(decision.new_status).toBe('Verified');

    await expect(
      page.getByText(/Report marked as Verified/)
    ).toBeVisible();

  });

  await test.step('Confirm saved verification status', async () => {

    const response = await request.get(`${API}/reports`);

    const data = await response.json();

    const saved = data.reports.find(
      item => item.id === report.id
    );

    expect(saved).toBeDefined();
    expect(saved.status).toBe('Verified');

  });

});

test('ST08 - Verified status visible to community', async ({
  page, request
}) => {

  const { report, mod, reporter } = await test.step(
    'Prepare an eligible report',
    () => prepareReport(request)
  );

  await test.step('Confirm initial Unverified status', async () => {

    await authenticate(page, reporter);

    await page.goto('/community');

    const card = page.locator('article').filter({
      hasText: report.description
    });

    await expect(
      card.getByText('UNVERIFIED', { exact: true })
    ).toBeVisible();

  });

  await test.step('Moderator approves the report', async () => {

    const response = await request.post(
      `${API}/moderation/reports/${report.id}/decision`,
      {
        headers: {
          Authorization: `Bearer ${mod.access_token}`
        },
        data: {
          new_status: 'Verified',
          reason: 'Supporting evidence and community votes reviewed.'
        }
      }
    );

    expect(response.status()).toBe(201);

  });

  await test.step('Community receives updated status', async () => {

    await page.reload();

    const card = page.locator('article').filter({
      hasText: report.description
    });

    await expect(
      card.getByText('VERIFIED', { exact: true })
    ).toBeVisible();

    await expect(
      card.getByText('UNVERIFIED', { exact: true })
    ).toHaveCount(0);

  });

});
