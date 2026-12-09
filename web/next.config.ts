import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // Django's URLs end in "/": keep it on /api/proxy/... instead of redirecting it away.
  skipTrailingSlashRedirect: true,
};

export default nextConfig;
