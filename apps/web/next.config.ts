import type { NextConfig } from "next";

const apiOrigin = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
const nextConfig: NextConfig = {
  output: "standalone",
  // Agent turns run up to 120 s; the 30 s default would drop an answer that was already paid for.
  experimental: { proxyTimeout: 150_000 },
  async rewrites() {
    return [{ source: "/cortex/api/:path*", destination: `${apiOrigin}/api/:path*` }];
  },
};

export default nextConfig;
