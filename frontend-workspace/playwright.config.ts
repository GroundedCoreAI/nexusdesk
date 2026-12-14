import { defineConfig } from '@playwright/test';

const baseURL = 'http://127.0.0.1:15185/workspace/';
export default defineConfig({
  testDir: './tests',
  workers: 2,
  fullyParallel: true,
  use: {baseURL, viewport: {width: 1440, height: 960}},
  webServer: {command: 'vite --host 127.0.0.1 --port 15185 --strictPort', url: baseURL},
});
