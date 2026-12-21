import { defineConfig, devices } from "@playwright/test";

// CHROME_PATH uses an installed Chrome where Playwright's own browser cannot be downloaded.
const chrome = process.env.CHROME_PATH;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:3100",
    permissions: ["clipboard-read", "clipboard-write"],
    launchOptions: chrome ? { executablePath: chrome } : {},
  },
  webServer: [
    {
      // Sample mode, with no rent data: answers come from demo/enquiries.json.
      command: "uv run leasing-desk serve --rents no-rent-data.parquet --port 8100",
      cwd: "../backend",
      url: "http://127.0.0.1:8100/api/status",
      env: { ANTHROPIC_API_KEY: "" },
    },
    {
      command: "npm run build && npm run start -- -H 127.0.0.1 -p 3100",
      url: "http://127.0.0.1:3100",
      env: { API_URL: "http://127.0.0.1:8100" },
      timeout: 240_000,
    },
  ],
});
