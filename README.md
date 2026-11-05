# LearnMate AI

AI 기반 개인 학습 코치 및 지식 관리 플랫폼 (MVP 개발 중). 계획은 [docs/plan.md](docs/plan.md), 무료 배포는 [docs/deploy.md](docs/deploy.md) 참고.

## 로컬 실행

### 1) DB (pgvector)
```bash
docker compose up -d db
```
Docker가 없다면 PostgreSQL 16 + pgvector 확장을 직접 설치하고 `learnmate` 계정/DB를 만든다.

### 2) 백엔드
```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp ../.env.example .env        # 값 수정
.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/python -m pytest      # 테스트 (learnmate_test DB 필요)
```
테스트용 DB: `createdb learnmate_test` (또는 `TEST_DATABASE_URL` 지정)

### 3) 프론트엔드
```bash
cd frontend
npm install
npm run dev                     # http://localhost:3000
```
브라우저는 `/api/*`로만 요청하고 Next.js가 `BACKEND_URL`(기본 `http://localhost:8000`)로 프록시한다.

## 현재 구현 상태
- [x] 인증 (가입/로그인/로그아웃/me, argon2, httpOnly 쿠키 JWT)
- [x] DB 스키마 (users, documents, document_chunks[pgvector], chat, quiz, attempts, notes)
- [x] 로그인·회원가입 화면, 보호 라우트
- [x] 문서 업로드·목록·상세·상태·삭제 API (검증, 사용자 격리)
- [ ] 문서 인덱싱(추출·청킹·임베딩) → RAG → 요약 → 문제 → 분석
