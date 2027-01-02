import { defineConfig, devices } from '@playwright/test'

/**
 * Konfigurasi Playwright untuk Fase 6 (Review Visual, Edge Cases & Finalisasi).
 * Dev server Vite (port 5173) dan backend (port 8000, Jalur A) assumed already
 * running. baseURL menunjuk ke dev server; tidak ada webServer karena layanan
 * sudah dihidupkan terpisah (selaras LOG-065/LOG-067).
 */
export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 2 : 1,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
})
