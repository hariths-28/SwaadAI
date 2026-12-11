import type { NextConfig } from "next";

// All data comes from the FastAPI backend through same-origin rewrites, so the
// phones only need one (HTTPS tunnel) URL and CORS never comes up.
const BACKEND = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  turbopack: {
    // Pin the workspace root so a stray lockfile in a parent folder is ignored.
    root: process.cwd(),
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${BACKEND}/api/:path*` },
      { source: "/static/:path*", destination: `${BACKEND}/static/:path*` },
      { source: "/webhooks/:path*", destination: `${BACKEND}/webhooks/:path*` },
      { source: "/mock/:path*", destination: `${BACKEND}/mock/:path*` },
    ];
  },
};

export default nextConfig;
