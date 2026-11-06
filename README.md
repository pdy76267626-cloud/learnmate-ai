# LearnMate AI

AI 기반 개인 학습 코치 및 지식 관리 플랫폼 (MVP 개발 중).
계획은 [docs/plan.md](docs/plan.md), 무료 배포는 [docs/deploy.md](docs/deploy.md) 참고.

## 로컬 실행 (Windows 기준)

준비물: **Git**, **Python 3.12+**, **Node.js 20.9+**, **Docker Desktop**(DB용), Gemini API 키(무료, 선택)

> Gemini 키 없이도 가입·업로드·목록·삭제는 동작한다. 단, 문서 처리(임베딩)는 키가 있어야 `완료`가 되고,
> 키가 없으면 업로드한 문서가 "AI 키가 설정되지 않아…" 사유로 `실패` 표시된다.
> 키는 [Google AI Studio](https://aistudio.google.com/apikey)에서 무료로 발급한다.

터미널을 3개 열어 순서대로 실행한다 (Git Bash 기준).

### 1) DB (pgvector) — 저장소 루트에서
```bash
docker compose up -d db
# 테스트용 DB (pytest 실행할 때만 필요)
docker compose exec db psql -U learnmate -c "CREATE DATABASE learnmate_test;"
```

### 2) 백엔드
```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate          # (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp ../.env.example .env                # 열어서 GEMINI_API_KEY 입력 (JWT_SECRET도 아무 긴 문자열로 변경)
uvicorn app.main:app --reload --port 8000
```
확인: http://localhost:8000/api/v1/health → `{"status":"ok"}`, API 문서: http://localhost:8000/docs

테스트: `python -m pytest` (Gemini 호출 없이 가짜 임베더로 실행)

### 3) 프론트엔드
```bash
cd frontend
npm install
npm run dev                            # http://localhost:3000
```
브라우저는 `/api/*`로만 요청하고 Next.js가 `BACKEND_URL`(기본 `http://localhost:8000`)로 프록시한다.

### 써보기
1. http://localhost:3000 → 회원가입
2. **내 자료** → PDF/TXT 업로드 → `처리 중` → `완료`(또는 `실패`와 사유)
3. 삭제, 과목 필터, 새로고침 후 유지 확인

## AI 질문 써보기
1. **내 자료**에서 자료를 올려 `완료` 상태로 만든다.
2. (처음 한 번) 내 키로 쓸 수 있는 모델 확인 — backend 폴더, 가상환경 활성화 상태:
   `python -m app.scripts.list_models` → 목록의 flash 계열 이름을 `backend/.env`에 `CHAT_MODEL=이름` 으로 넣고 백엔드 재시작
3. **AI 질문** 메뉴에서 질문을 입력 (Enter 전송, Shift+Enter 줄바꿈)
   - 답변 아래 **출처**(문서명·페이지)를 눌러 근거 발췌를 확인
   - 자료에 근거가 없으면 "자료에서 근거를 찾지 못했어요"로 안내
   - 질문 범위: 입력창 위 "질문 범위"에서 전체 자료 또는 특정 문서만 선택
   - 대화는 자동 저장되고 왼쪽 목록에서 다시 열거나 삭제할 수 있다
4. 근거 판정이 너무 엄격/느슨하면 `backend/.env`의 `RELEVANCE_THRESHOLD`(기본 0.5)를 조정.
   점수는 http://localhost:8000/docs 의 `POST /api/v1/ai/search` 로 확인할 수 있다 (관련 질문과 무관한 질문의 점수 사이로 설정).

## 문제 해결
| 증상 | 원인/해결 |
|------|-----------|
| 백엔드 시작 시 `connection refused` | DB 컨테이너가 꺼져 있음 → `docker compose up -d db` |
| 화면에서 "서버에 연결할 수 없습니다" / "요청 처리 중 오류" | 백엔드(8000)가 실행 중인지 확인. Windows에서 프록시가 `localhost`(IPv6)로 연결하지 못하는 경우: `frontend/.env.local`에 `BACKEND_URL=http://127.0.0.1:8000` 한 줄을 넣고 `npm run dev` 재시작 |
| 업로드가 항상 `실패`(AI 키…) | `backend/.env`의 `GEMINI_API_KEY` 설정 후 백엔드 재시작 |
| `docker compose` 인식 불가 | Docker Desktop 실행 여부 확인 |

## 현재 구현 상태
- [x] 인증 (가입/로그인/로그아웃/me, argon2, httpOnly 쿠키 JWT)
- [x] DB 스키마 (users, documents, document_chunks[pgvector], chat, quiz, attempts, notes)
- [x] 문서 업로드·목록·상세·상태·삭제 API (검증, 사용자 격리)
- [x] 문서 인덱싱: PDF/TXT 추출 → 청킹(페이지 유지) → Gemini 임베딩 → pgvector, 백그라운드 처리
- [x] 화면: 로그인/가입, 내 자료(업로드·상태 자동 갱신·삭제·과목 필터)
- [x] AI 질문 API: 사용자 범위 벡터 검색, 근거 부족 거절, 출처 표시(메타데이터 기반), 호출 제한
- [x] AI 질문 화면: 대화 기록 저장·열기·삭제, 출처 표시, 자료 범위 선택, 오류 시 입력 복원
- [ ] 요약 → 문제 → 분석
