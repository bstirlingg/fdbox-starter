import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Static site for Netlify (brief §5.8 / §7). No Node server at runtime.
  output: "export",
  // next/image optimisation needs a server; static export serves files as-is.
  images: {
    unoptimized: true,
  },
  // Turbopack CSS pipeline from create-next-app (Tailwind v4).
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
