import type { NextConfig } from "next";

// 브라우저는 항상 같은 출처(/api/*)로 요청하고, Next.js가 FastAPI로 프록시한다.
// -> CORS/SameSite 쿠키 문제 없이 httpOnly 쿠키 인증 사용 가능
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
};

export default nextConfig;
