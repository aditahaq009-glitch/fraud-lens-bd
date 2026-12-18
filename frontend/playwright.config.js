const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './e2e',
  timeout: 30000,
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,

  reporter: [
    ['list'],
    ['html', { open: 'never' }]
  ],

  use: {
    baseURL: 'http://localhost:3000',
    browserName: 'chromium',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    trace: 'retain-on-failure'
  },

  webServer: [
    {
      command: 'python -m uvicorn main:app --port 8001',
      cwd: '../backend',
      url: 'http://127.0.0.1:8001',
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        DATABASE_URL: 'sqlite:///./playwright_test.db',
        UPLOAD_DIR: './playwright_uploads',
        JWT_SECRET_KEY: 'playwright-testing-only-secret-key-123456',
        ALLOWED_ORIGINS: 'http://localhost:3000'
      }
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:3000',
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        NEXT_PUBLIC_API_URL: 'http://127.0.0.1:8001'
      }
    }
  ]
});

