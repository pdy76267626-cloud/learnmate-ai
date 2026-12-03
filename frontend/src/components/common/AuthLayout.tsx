import { ThemeToggle } from "@/components/common/ThemeToggle";

/** 로그인·회원가입·비밀번호 찾기 화면이 함께 쓰는 '뜯어 놓은 노트 한 장' 틀 */
export function AuthLayout({
  subtitle,
  children,
}: {
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-12">
      <ThemeToggle className="theme-toggle-float" />
      <div className="pad-sheet w-full max-w-sm pb-8 pl-16 pr-8 pt-12">
        <h1 className="text-3xl">LearnMate AI</h1>
        <p className="mt-1 text-sm text-zinc-500">{subtitle}</p>
        {children}
      </div>
    </main>
  );
}
