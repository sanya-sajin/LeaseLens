import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Cache Components: each data function opts into caching with "use cache";
  // pages ship a static shell instantly and stream the rest.
  cacheComponents: true,
  agentRules: false, // don't generate AGENTS.md
  experimental: { agentUpgrade: false },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
