# LearnMate AI

[![CI](https://github.com/pdy76267626-cloud/learnmate-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/pdy76267626-cloud/learnmate-ai/actions/workflows/ci.yml)

내 PDF·TXT 자료를 올리면 **자료에 근거해서만** 답하고, 요약·연습 문제·오답 노트·학습 분석까지 이어 주는 AI 학습 코치입니다.
(1인 2주 개발 데모 프로젝트 · 무료 서비스만 사용: Gemini 무료 티어, PostgreSQL+pgvector)

| 기능 | 설명 |
|---|---|
| 자료 관리 | PDF/TXT 업로드 → 텍스트 추출 → 조각 나누기 → 임베딩 → pgvector 저장 (백그라운드 처리·상태 표시, **한도·일시 오류로 실패하면 삭제 없이 '다시 시도'**) |
| AI 질문 (RAG) | 내 자료에서만 검색해 답변, **출처(문서명·쪽) 표시**, 근거가 없으면 "찾지 못했어요"로 거절, 대화 기록 저장 |
| 요약·노트 | 긴 자료도 부분 요약 후 합치는 요약 + 핵심 개념 추출, 노트 저장·수정 |
| 연습 문제 | 핵심 개념 범위의 4지선다 생성(항목별 검증), 풀이·**서버 채점**·해설·출처·풀이 기록 |
| 오답 노트 | 틀린 문제 자동 수집, 개념별 필터, 틀린 문제만 다시 풀기, 맞히면 '해결됨' |
| 학습 분석 | 정답률·개념별 취약 판정·점수 추이(SQL 계산) + AI 학습 조언(수치 해석만) |
| 보호 장치 | 사용자별 데이터 격리, 호출량 제한, 프롬프트 인젝션 완화, 실패해도 일관된 상태 |

## 구조

```mermaid
flowchart LR
  B[브라우저] -->|/api/* 프록시, 같은 출처 쿠키| N[Next.js 16<br/>화면 · proxy.ts 인증 리다이렉트]
  N --> F[FastAPI<br/>인증 · 문서 · AI · 퀴즈 · 분석]
  F --> P[(PostgreSQL 16<br/>+ pgvector)]
  F -->|임베딩 · 생성| G[Gemini API]
```

기술: Next.js 16 · React 19 · Tailwind 4 / FastAPI · SQLAlchemy 2 · psycopg3 / PostgreSQL 16 + pgvector(768차원, HNSW) / Google Gemini(`google-genai`). 자세한 설계 판단은 [docs/architecture.md](docs/architecture.md).

## 빠른 시작

준비물: **Git**, **Python 3.12+**, **Node.js 20.9+**, **Docker Desktop**(DB용), Gemini API 키(무료, [발급](https://aistudio.google.com/apikey))

> Gemini 키 없이도 가입·업로드·목록·삭제는 동작하지만, 문서 처리(임베딩)와 모든 AI 기능은 키가 있어야 합니다.
> 키가 없으면 업로드한 문서가 "AI 키가 설정되지 않아…" 사유로 `실패` 표시됩니다.

터미널 3개를 열어 순서대로 실행합니다 (Git Bash 기준).

**1) DB** — 저장소 루트에서
```bash
docker compose up -d db
docker compose exec db psql -U learnmate -c "CREATE DATABASE learnmate_test;"   # pytest 실행할 때만 필요
```

**2) 백엔드**
```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate          # (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
cp ../.env.example .env                # 열어서 GEMINI_API_KEY 입력, JWT_SECRET 은 아무 긴 문자열로 변경
uvicorn app.main:app --reload --port 8000
```
확인: http://localhost:8000/api/v1/health → `{"status":"ok"}` · API 문서: http://localhost:8000/docs
(`.env` 는 **backend 폴더에서 uvicorn 을 실행할 때** 읽힙니다.)

**3) 프론트엔드**
```bash
cd frontend
npm install
npm run dev                            # http://localhost:3000
```
브라우저는 `/api/*` 로만 요청하고 Next.js 가 `BACKEND_URL`(기본 `http://localhost:8000`)로 프록시합니다.

**써보기**: 가입 → **내 자료**에 [샘플 PDF](backend/app/scripts/eval_data/eval_material.pdf) 업로드 → **AI 질문** → 자료 상세에서 **요약 → 문제 만들기 → 풀기** → **오답 노트** → **학습 분석**.
기능별 상세와 평가 도구는 [docs/usage.md](docs/usage.md), 발표·시연 순서는 [docs/demo.md](docs/demo.md).

## 설정

`backend/.env` 로 바꿉니다 (전체 목록과 설명은 [.env.example](.env.example)). 자주 쓰는 것:

| 설정 | 기본 | 설명 |
|---|---|---|
| `GEMINI_API_KEY` | (없음) | 필수. 무료 키 |
| `CHAT_MODEL` | `gemini-flash-latest` 권장 | 내 키로 쓸 수 있는 모델: `python -m app.scripts.list_models` |
| `RELEVANCE_THRESHOLD` | 0.55 권장 | 근거 부족 판정 임계값 (Day 7 평가로 정함) |
| `CHAT_RATE_PER_MINUTE` | 10 | 질문·요약·문제 생성·조언 합산 호출 제한(사용자별) |
| `UPLOAD_RATE_PER_MINUTE` / `MAX_DOCUMENTS_PER_USER` | 5 / 50 | 업로드 제한 |

무료 티어는 호출 한도가 낮습니다. 한도(429)에 걸리면 화면에 안내가 나오고, 잠시 뒤 다시 시도하면 됩니다.

## 테스트

푸시할 때마다 GitHub Actions(`.github/workflows/ci.yml`)가 백엔드 pytest(pgvector DB 포함)와 프론트 lint·빌드·타입 검사를 자동 실행합니다. 의존성은 `backend/requirements.txt` 에 검증된 버전으로 고정되어 있습니다(Python 3.12 / 3.13 에서 확인).

```bash
cd backend && python -m pytest        # 292개, Gemini 호출 없이 가짜 임베더·가짜 LLM 으로 실행 (테스트용 DB 필요)
cd frontend && npm run lint && npm run build && npx tsc --noEmit   # 타입 검사는 빌드가 타입 파일을 만든 뒤에 실행
```
- 인증·사용자 격리·삭제 연쇄·호출 제한·AI 오류 처리는 `backend/tests/test_integration.py` 가 OpenAPI 라우트 전체를 대상으로 점검합니다 (엔드포인트를 추가하고 점검을 빠뜨리면 실패).
- 브라우저 화면 흐름은 개발 중 Playwright 스크립트(가짜 AI)로 확인했고 저장소에는 포함하지 않았습니다.
- **실제 Gemini 품질**은 자동 테스트로 확인할 수 없어 별도 평가 도구를 둡니다: `python -m app.scripts.eval_rag`(검색·거절), `python -m app.scripts.eval_quiz`(문제 품질) — [docs/usage.md](docs/usage.md#rag-평가튜닝).

## 알려진 한계

- **AI 품질은 표본이 작게만 검증됨**: RAG는 샘플 자료 1개·질문 20개(답 있는 15개는 모두 정답·출처 정상, 답 없는 5개 중 4개 거절 확인, 1개는 무료 한도로 미확인), 문제 품질은 8문항을 사람이 대조. 새 문제 프롬프트·학습 조언·오답 흐름의 실제 Gemini 품질은 시연 전에 직접 확인해야 합니다.
- **무료 한도**: Gemini 무료 티어는 분당·일일 호출이 적어 요약·문제 생성이 몰리면 429가 납니다(앱 쪽 제한과 재시도는 있음).
- 호출 제한은 서버 메모리 기반(단일 서버 가정). 계정 삭제·비밀번호 재설정·이메일 인증은 없습니다.
- 지원 형식은 텍스트가 있는 PDF/TXT입니다(스캔본은 `실패` 처리, OCR 없음). 한 번에 최대 20MB·150쪽·조각 400개.
- 퀴즈는 "옳은 것 고르기" 4지선다만 만듭니다("틀린 것 고르기"는 검증 부담 때문에 제외).
- 배포 가이드([docs/deploy.md](docs/deploy.md))는 문서로만 작성했고 실제 배포로 검증하지 않았습니다.

## 문제 해결
| 증상 | 원인/해결 |
|------|-----------|
| 백엔드 시작 시 `connection refused` | DB 컨테이너가 꺼져 있음 → `docker compose up -d db` |
| 화면에서 "서버에 연결할 수 없습니다" / "요청 처리 중 오류" | 백엔드(8000)가 실행 중인지 확인. Windows에서 프록시가 `localhost`(IPv6)로 연결하지 못하는 경우: `frontend/.env.local`에 `BACKEND_URL=http://127.0.0.1:8000` 한 줄을 넣고 `npm run dev` 재시작 |
| 업로드가 항상 `실패`(AI 키…) | `backend/.env`의 `GEMINI_API_KEY` 설정 후 백엔드 재시작 |
| `docker compose` 인식 불가 | Docker Desktop 실행 여부 확인 |
| 백엔드가 `Waiting for application startup.` 에서 멈춤 / `DB 잠금 대기 시간이 초과` 오류 | 이전에 켜 둔 uvicorn 터미널이 남아 DB를 붙잡고 있는 경우가 대부분 → 모든 uvicorn 창 종료 후 재시작. 그래도 안 되면 `docker compose restart db`. DB 접속 자체가 안 되면 10초 후 오류로 끝남(`docker compose ps` 로 db 상태 확인) |

## 문서

- [docs/usage.md](docs/usage.md) 기능별 사용법 · 평가 도구 · 호출 제한
- [docs/architecture.md](docs/architecture.md) 설계 판단 · 데이터 모델 · 보안 규칙
- [docs/demo.md](docs/demo.md) 시연 시나리오 · 사전 점검 · 막혔을 때
- [docs/plan.md](docs/plan.md) 14일 개발 기록 · 평가 결과 · 설계 변경 이유
- [docs/deploy.md](docs/deploy.md) 무료 배포(Vercel + Render + Supabase) 절차
