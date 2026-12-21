import type { NextConfig } from "next";

// The Python API. Read at build time, so set API_URL before `npm run build`.
const api = process.env.API_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
  // Two calls to Claude can take up to a minute each, with a retry.
  experimental: { proxyTimeout: 150_000 },
};

export default config;
