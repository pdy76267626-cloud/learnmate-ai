import type { NextConfig } from "next";

// 브라우저는 항상 같은 출처(/api/*)로 요청하고, Next.js가 FastAPI로 프록시한다.
// -> CORS/SameSite 쿠키 문제 없이 httpOnly 쿠키 인증 사용 가능
// 주의: Windows에서 "localhost"가 IPv6(::1)로 해석되어 연결이 거절되는 경우가 있어 127.0.0.1을 기본값으로 쓴다.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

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
