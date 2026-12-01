import {defineConfig} from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  workers: 1,
  timeout: 30000,
  reporter: 'list',
  outputDir: '../.runtime/e2e/results',
  use: {baseURL: process.env.E2E_BASE_URL || 'http://127.0.0.1:3001',
    viewport: {width: 1440, height: 1000}, trace: 'retain-on-failure', screenshot: 'only-on-failure'},
});
