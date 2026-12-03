"use client";

import { useState } from "react";

/** 복구 코드 표시: 복사·저장 버튼. 코드는 서버에 해시로만 있어서 지금이 아니면 다시 볼 수 없다. */
export function RecoveryCodeBox({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* 복사가 막힌 환경: 직접 선택해서 복사하면 된다 */
    }
  }

  function download() {
    const blob = new Blob(
      [`LearnMate AI 복구 코드\n\n${code}\n\n비밀번호를 잊었을 때 이 코드와 가입 이메일로 비밀번호를 다시 설정할 수 있습니다.\n한 번 쓰면 새 코드로 바뀝니다. 다른 사람에게 보여 주지 마세요.\n`],
      { type: "text/plain;charset=utf-8" },
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "learnmate-recovery-code.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <p
        aria-label="복구 코드"
        className="select-all rounded-lg border border-dashed border-zinc-400 bg-zinc-50 px-3 py-3 text-center font-mono text-lg font-bold tracking-wider"
      >
        {code}
      </p>
      <div className="mt-2 flex gap-2">
        <button type="button" onClick={copy} className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm hover:bg-zinc-100">
          {copied ? "복사됨 ✓" : "복사"}
        </button>
        <button type="button" onClick={download} className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm hover:bg-zinc-100">
          파일로 저장
        </button>
      </div>
    </div>
  );
}
