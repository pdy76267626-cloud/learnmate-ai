import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// 1차 방어선: 인증 쿠키가 아예 없으면 보호 페이지 진입 전에 /login 으로 보낸다.
// 쿠키가 유효한지는 각 페이지가 /auth/me 로 확인하고, 실제 권한 검사는 항상 FastAPI에서 수행한다.
export function proxy(request: NextRequest) {
  if (!request.cookies.has("access_token")) {
    const url = new URL("/login", request.url);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/documents/:path*", "/study/:path*", "/quizzes/:path*", "/wrong-notes/:path*", "/analytics/:path*", "/account/:path*"],
};
