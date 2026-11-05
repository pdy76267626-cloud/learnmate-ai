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

## 문제 해결
| 증상 | 원인/해결 |
|------|-----------|
| 백엔드 시작 시 `connection refused` | DB 컨테이너가 꺼져 있음 → `docker compose up -d db` |
| 화면에서 "서버에 연결할 수 없습니다" | 백엔드(8000)가 실행 중인지 확인 |
| 업로드가 항상 `실패`(AI 키…) | `backend/.env`의 `GEMINI_API_KEY` 설정 후 백엔드 재시작 |
| `docker compose` 인식 불가 | Docker Desktop 실행 여부 확인 |

## 현재 구현 상태
- [x] 인증 (가입/로그인/로그아웃/me, argon2, httpOnly 쿠키 JWT)
- [x] DB 스키마 (users, documents, document_chunks[pgvector], chat, quiz, attempts, notes)
- [x] 문서 업로드·목록·상세·상태·삭제 API (검증, 사용자 격리)
- [x] 문서 인덱싱: PDF/TXT 추출 → 청킹(페이지 유지) → Gemini 임베딩 → pgvector, 백그라운드 처리
- [x] 화면: 로그인/가입, 내 자료(업로드·상태 자동 갱신·삭제·과목 필터)
- [ ] RAG 채팅 → 요약 → 문제 → 분석
