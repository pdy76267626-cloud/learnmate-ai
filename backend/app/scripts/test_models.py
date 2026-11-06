"""후보 모델을 앱과 똑같은 방식(시스템 프롬프트 + 구조화 JSON 출력)으로 실제 호출해 본다.

사용: (backend 폴더, 가상환경 활성화 상태)
  python -m app.scripts.test_models                      # 기본 후보 몇 개를 차례로 시험
  python -m app.scripts.test_models 모델이름1 모델이름2   # 지정한 모델만 시험

'OK'가 나온 모델을 backend/.env 의 CHAT_MODEL 에 넣고 백엔드를 재시작한다.
(호출 1회씩이라 무료 한도 소모는 아주 작다.)
"""

import sys
import time

from google import genai
from google.genai import types

from app.core.config import settings
from app.services.llm import SYSTEM_PROMPT, LLMAnswer

DEFAULT_CANDIDATES = [
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

SAMPLE = (
    "<question>\nRAG에서 청킹을 왜 하나요?\n</question>\n\n<sources>\n"
    '<source id="1" title="샘플.txt" page="-">\n'
    "청킹은 긴 문서를 검색하기 좋은 작은 조각으로 나누는 과정입니다. "
    "조각이 너무 크면 불필요한 내용이 섞이고, 너무 작으면 문맥이 끊깁니다.\n"
    "</source>\n</sources>"
)


def try_model(client, model: str) -> tuple[bool, str]:
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=LLMAnswer,
        temperature=0.2,
    )
    start = time.monotonic()
    try:
        res = client.models.generate_content(model=model, contents=SAMPLE, config=config)
        out = res.parsed if isinstance(res.parsed, LLMAnswer) else LLMAnswer.model_validate_json(res.text)
    except Exception as e:  # 사유를 그대로 보여주는 것이 목적
        code = getattr(e, "code", "?")
        return False, f"실패 (code={code}) {str(e)[:220]}"
    secs = time.monotonic() - start
    if not out.answerable or out.used_sources != [1] or not out.answer.strip():
        return False, f"호출은 됐지만 기대한 형식/내용이 아님 ({secs:.1f}s): {out}"
    return True, f"OK ({secs:.1f}s) 답변: {out.answer.strip()[:70]}"


def main() -> None:
    if not settings.gemini_api_key:
        raise SystemExit("backend/.env 에 GEMINI_API_KEY 를 먼저 설정하세요.")
    models = sys.argv[1:] or DEFAULT_CANDIDATES
    client = genai.Client(api_key=settings.gemini_api_key)
    good = []
    for m in models:
        ok, msg = try_model(client, m)
        print(f"[{'OK' if ok else '실패'}] {m}\n      {msg}")
        if ok:
            good.append(m)
        time.sleep(1)
    print("\n== 결과 ==")
    if good:
        print("사용 가능:", ", ".join(good))
        print(f"→ backend/.env 에 CHAT_MODEL={good[0]} 를 넣고 백엔드를 재시작하세요.")
    else:
        print("사용 가능한 모델이 없습니다. 위의 실패 사유(code, 메시지)를 알려주세요.")


if __name__ == "__main__":
    main()
