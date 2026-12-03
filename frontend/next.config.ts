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
  async headers() {
    // 기본 보안 헤더: 다른 사이트가 화면을 iframe 으로 씌우는 것, 파일 형식 추측, 주소(Referer) 유출을 막는다
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
};

export default nextConfig;
