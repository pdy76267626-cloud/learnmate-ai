import type { Metadata } from "next";
import { SlowServerNotice } from "@/components/common/SlowServerNotice";
import "./globals.css";

export const metadata: Metadata = {
  title: "LearnMate AI",
  description: "AI 기반 개인 학습 코치 및 지식 관리 플랫폼",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko" className="h-full antialiased" suppressHydrationWarning>
      <head>
        {/* 저장된 테마(칠판)를 화면이 그려지기 전에 적용해서 깜빡임을 막는다 */}
        <script
          dangerouslySetInnerHTML={{
            __html:
              'try{if(localStorage.getItem("lm-theme")==="chalk")document.documentElement.setAttribute("data-theme","chalk")}catch(e){}',
          }}
        />
        {/* 손글씨 제목용 글꼴. 못 불러오면 기본 손글씨 계열 글꼴로 대신 표시된다 */}
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font -- App Router: 루트 레이아웃이라 모든 페이지에 적용됨 */}
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Gaegu:wght@400;700&display=swap"
        />
      </head>
      <body className="min-h-full flex flex-col">
        {children}
        <SlowServerNotice />
      </body>
    </html>
  );
}
