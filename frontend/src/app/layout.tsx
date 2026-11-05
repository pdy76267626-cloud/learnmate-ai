import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LearnMate AI",
  description: "AI 기반 개인 학습 코치 및 지식 관리 플랫폼",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
