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

## 요약·핵심 개념·노트 (Day 8)
1. **내 자료**에서 `완료`된 자료의 제목(또는 `열기`)을 눌러 상세 화면으로 이동
2. **AI 요약 만들기** → 백그라운드에서 요약과 핵심 개념(5~10개)을 생성 (긴 자료는 부분 요약 후 합치는 map-reduce, 호출 수는 최대 7회). 만드는 동안 화면을 열어 두면 자동으로 갱신
3. **요약을 노트로 저장**, 직접 **메모** 작성·수정·삭제. 노트는 자료를 지워도 남는다
- 실패하면 사유가 표시되고, 이전에 만든 요약은 지워지지 않는다. 한도(429)면 잠시 뒤 다시 시도
- 핵심 개념은 이후 문제 생성(Day 9)에서 "문제가 다루는 개념"을 이 목록에서만 고르는 데 쓰인다

## 연습 문제 만들기 (Day 9)
1. 자료 상세 화면에서 먼저 **AI 요약**을 만들어 핵심 개념을 추출 (문제는 이 개념 목록에서만 출제)
2. **연습 문제** 영역에서 문항 수(3~10)·난이도를 고르고 **문제 만들기** → 백그라운드로 생성, 끝나면 `문제 보기`
3. `문제 보기`에서 4지선다 문제를 풀고(모든 문제에 답해야 제출 가능) **제출하고 채점하기** → 점수, 문제별 정오답·정답·해설·출처(자료명·쪽)를 본다. 정답·해설은 **제출 후에만** 화면/API에 나오며, 채점은 서버가 한다
4. **다시 풀기**, **이전 풀이 기록**(점수·날짜, 결과 다시 보기)
- AI가 만든 문제는 하나씩 검증한다: 보기 4개(서로 다름), 정답 위치 범위, 핵심 개념 목록에 있는 개념만, 근거 자료 번호가 실제 범위 안. 조건에 못 맞는 문제는 버리고, 요청 수의 절반 미만이면 통째로 실패 처리
- 보기는 서버에서 섞어 정답 위치가 한쪽으로 몰리지 않게 한다. 각 문제는 근거 조각(source_chunk)을 기록한다
- 자료당 동시에 한 번만 생성, 사용자당 퀴즈 50개까지

### 문제 품질 평가 (Day 9)
```bash
python -m app.scripts.eval_quiz                    # 샘플 자료로 8문항 (호출 3회: 요약·문제 생성·풀이 재검증)
python -m app.scripts.eval_quiz --count 10 --difficulty hard
python -m app.scripts.eval_quiz --no-solve         # 풀이 재검증 생략(호출 2회)
```
실제 Gemini로 앱과 같은 순서(요약→핵심 개념→문제 생성→검증)를 돌리고 `quiz_eval_report.txt` 를 만든다. 문제별로 정답·해설·근거 조각, 풀이자(같은 모델이 정답 없이 푼 결과) 일치 여부, 정답 위치/긴 보기 편향을 보여준다. 같은 모델이 만들고 푸는 한계가 있어 '확정'이 아니라 사람이 볼 후보를 추리는 용도다.
`backend/app/scripts/eval_data/eval_material.pdf` 는 같은 내용의 3쪽짜리 평가용 PDF — 앱에 올려 화면에서 요약·문제 만들기를 해볼 때 쓴다.

## 오답 노트 (Day 11)
1. 퀴즈를 풀면 **틀린 문제가 자동으로** 상단 메뉴 **오답 노트**에 모인다 (별도 저장 없이 풀이 기록에서 계산)
2. **다시 풀 문제** 탭: 가장 최근 풀이에서 틀린 문제 (많이 틀린 것 먼저). **해결됨** 탭: 틀린 적은 있지만 최근 풀이에서 맞힌 문제. **개념** 필터로 약한 개념만 볼 수 있다
3. 각 카드에서 정답·내 최근 선택·해설·출처·"몇 번 풀어 몇 번 틀렸는지"를 확인하고, **이 N문제 다시 풀기**로 틀린 문제만 다시 푼다 (한 번에 최대 30문제, 서버 채점). 맞히면 해결됨으로 옮겨지고, 다시 틀리면 틀린 횟수가 늘며 미해결에 남는다
- 오답 노트에 있는(=사용자가 이미 풀어서 정답을 본) 문제만 다시 풀 수 있다. 다른 사용자의 문제나 안 푼 문제는 422
- 다시 풀기는 `kind=retry` 풀이 기록으로 남아 통계(Day 12)에는 반영되지만, 퀴즈의 "이전 풀이 기록"과 전체 풀이 상한에는 섞이지 않는다

## RAG 평가·튜닝 (Day 7)
실제 Gemini로 검색 품질을 재고 설정값을 추천받는다. DB 없이 동작하고, backend 폴더에서 가상환경을 켠 상태로 실행한다.
```bash
python -m app.scripts.eval_rag          # 샘플 자료·질문 20개(답 있음 15 / 없음 5)로 평가
python -m app.scripts.eval_rag --llm    # + 실제 답변/거절 판정까지 점검 (느림, 호출 약 20회)
python -m app.scripts.eval_rag --corpus 내자료.txt --questions 내질문.json --sizes 500,900,1400
```
- 출력: 조각 크기별 적중률(top1/top3/top5), 점수 분포, 추천 `CHUNK_SIZE` / `CHUNK_OVERLAP` / `RELEVANCE_THRESHOLD` (결과는 `eval_report.txt`에도 저장)
- 추천값을 `backend/.env`에 넣고 백엔드 재시작. 조각 크기를 바꾸면 이미 올린 자료는 다시 업로드해야 반영된다.
- 질문 파일 형식: `[{"q": "질문", "gold": "자료 안에 있는 정답 문구", "answerable": true}, {"q": "자료에 없는 질문", "gold": null, "answerable": false}]`
- 한도(429)에 걸리면 스크립트가 알아서 기다렸다 재시도한다.

## 문제 해결
| 증상 | 원인/해결 |
|------|-----------|
| 백엔드 시작 시 `connection refused` | DB 컨테이너가 꺼져 있음 → `docker compose up -d db` |
| 화면에서 "서버에 연결할 수 없습니다" / "요청 처리 중 오류" | 백엔드(8000)가 실행 중인지 확인. Windows에서 프록시가 `localhost`(IPv6)로 연결하지 못하는 경우: `frontend/.env.local`에 `BACKEND_URL=http://127.0.0.1:8000` 한 줄을 넣고 `npm run dev` 재시작 |
| 업로드가 항상 `실패`(AI 키…) | `backend/.env`의 `GEMINI_API_KEY` 설정 후 백엔드 재시작 |
| `docker compose` 인식 불가 | Docker Desktop 실행 여부 확인 |
| 백엔드가 `Waiting for application startup.` 에서 멈춤 / `DB 잠금 대기 시간이 초과` 오류 | 이전에 켜 둔 uvicorn 터미널이 남아 DB를 붙잡고 있는 경우가 대부분 → 모든 uvicorn 창 종료 후 재시작. 그래도 안 되면 `docker compose restart db`. DB 접속 자체가 안 되면 10초 후 오류로 끝남(`docker compose ps` 로 db 상태 확인) |

## 현재 구현 상태
- [x] 인증 (가입/로그인/로그아웃/me, argon2, httpOnly 쿠키 JWT)
- [x] DB 스키마 (users, documents, document_chunks[pgvector], chat, quiz, attempts, notes)
- [x] 문서 업로드·목록·상세·상태·삭제 API (검증, 사용자 격리)
- [x] 문서 인덱싱: PDF/TXT 추출 → 청킹(페이지 유지) → Gemini 임베딩 → pgvector, 백그라운드 처리
- [x] 화면: 로그인/가입, 내 자료(업로드·상태 자동 갱신·삭제·과목 필터)
- [x] AI 질문 API: 사용자 범위 벡터 검색, 근거 부족 거절, 출처 표시(메타데이터 기반), 호출 제한
- [x] AI 질문 화면: 대화 기록 저장·열기·삭제, 출처 표시, 자료 범위 선택, 오류 시 입력 복원
- [x] RAG 평가 세트 20문항 + 평가·튜닝 스크립트
- [x] 요약(map-reduce)·핵심 개념 추출·노트 저장/수정/삭제, 문서 상세 화면
- [x] 문제 생성(JSON 검증·개념 제한·근거 조각 기록)·문제 확인 화면
- [x] 문제 풀이 화면·서버 채점·풀이 기록(attempt set)
- [x] 오답 노트: 틀린 문제 자동 모음·개념 필터·해결됨 처리·틀린 문제만 다시 풀기
- [ ] 통계·분석
