// Integration browser suite with real PostgreSQL, independent API/Vite ports and sequential
// workers. Require a dedicated *_e2e database because prepare_e2e clears its tables before the
// server starts. Mobile uses Chromium device emulation, not physical iOS Safari.

import { defineConfig, devices } from '@playwright/test'

const python =
  process.env.E2E_PYTHON ||
  (process.platform === 'win32'
    ? '../backend/.venv/Scripts/python.exe'
    : '../backend/.venv/bin/python')
const database = process.env.E2E_DATABASE_URL
if (!database || !new URL(database).pathname.endsWith('_e2e'))
  throw new Error('E2E_DATABASE_URL must name a dedicated *_e2e PostgreSQL database.')

export default defineConfig({
  testDir: './e2e-persistence',
  outputDir: './test-results/persistence',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:5175',
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 1000 } },
    },
    { name: 'mobile', use: { ...devices['iPhone 13'], defaultBrowserType: 'chromium' } },
  ],
  webServer: [
    {
      command: `"${python}" ../backend/scripts/prepare_e2e.py && "${python}" -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8002`,
      url: 'http://127.0.0.1:8002/api/v1/ready',
      reuseExistingServer: false,
      timeout: 30000,
      env: {
        APP_ENV: 'test',
        DATABASE_URL: database,
        PERSISTENCE_ENABLED: 'true',
        CORS_ORIGINS: '["http://127.0.0.1:5175"]',
        SIGNUP_RATE_LIMIT: '100',
        // Keep tests offline and independent of a developer's local .env.
        PHISHING_FEED_ENABLED: 'false',
        AI_REVIEW_ENABLED: 'false',
      },
    },
    // E2E_BUILT=1 runs the same suite against the built site with the production security
    // headers (CSP) from vercel.json instead of the Vite dev server. Run `npm run build` first.
    process.env.E2E_BUILT === '1'
      ? {
          command: 'node e2e-preview/serve.mjs',
          url: 'http://127.0.0.1:5175',
          reuseExistingServer: false,
          env: { PORT: '5175', API_PROXY_TARGET: 'http://127.0.0.1:8002' },
        }
      : {
          command: 'npm run dev -- --port 5175',
          url: 'http://127.0.0.1:5175',
          reuseExistingServer: false,
          env: { API_PROXY_TARGET: 'http://127.0.0.1:8002' },
        },
  ],
})
