import { defineConfig, devices } from "@playwright/test"

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 45_000,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8080",
    actionTimeout: 8000,
    trace: "retain-on-failure",
  },
})
