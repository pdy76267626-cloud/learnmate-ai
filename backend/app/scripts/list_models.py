"""내 API 키로 답변 생성(generateContent)에 쓸 수 있는 모델 목록을 출력한다.

사용: (backend 폴더, 가상환경 활성화 상태에서)  python -m app.scripts.list_models
출력된 이름 중 'flash'가 들어간 것을 골라 backend/.env 의 CHAT_MODEL 에 넣는다.
"""

from google import genai

from app.core.config import settings


def main() -> None:
    if not settings.gemini_api_key:
        raise SystemExit("backend/.env 에 GEMINI_API_KEY 를 먼저 설정하세요.")
    client = genai.Client(api_key=settings.gemini_api_key)
    names = sorted(
        m.name.removeprefix("models/")
        for m in client.models.list()
        if "generateContent" in (m.supported_actions or [])
    )
    print(f"현재 설정: CHAT_MODEL={settings.chat_model}")
    print(f"{'(사용 가능)' if settings.chat_model in names else '(목록에 없음 → 아래에서 골라 .env 수정)'}\n")
    print("generateContent 지원 모델:")
    for n in names:
        print("  -", n)


if __name__ == "__main__":
    main()
