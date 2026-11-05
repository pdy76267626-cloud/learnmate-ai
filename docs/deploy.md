# 무료 배포 가이드 (Vercel + Render + Supabase)

모두 카드 없이 가능한 무료 플랜 기준. 무료 정책은 바뀔 수 있으니 가입 시 각 서비스의 현재 조건을 확인할 것.
이 문서의 절차는 아직 실제 배포로 검증하지 않았다 (개발 환경에서 외부 접속 불가).

## 구성

```
브라우저 → Vercel(Next.js) ──/api/* 프록시──▶ Render(FastAPI) ──▶ Supabase(Postgres + pgvector)
```

## 1. Supabase (DB)
1. 프로젝트 생성 → Database 비밀번호 저장.
2. SQL Editor에서 `create extension if not exists vector;` 실행 (앱 기동 시에도 시도함).
3. Connect 화면에서 **Session pooler** 연결 문자열을 복사한다.
   - Render 무료는 IPv6 직접 연결이 안 될 수 있어 Direct 대신 pooler(IPv4)를 쓴다.
4. SQLAlchemy 형식으로 바꾼다: `postgresql+psycopg://postgres.<ref>:<비밀번호>@<host>:5432/postgres`

## 2. Render (API)
1. New → Blueprint → 이 저장소 선택 (`render.yaml` 사용).
2. 환경변수 입력: `DATABASE_URL`(위 문자열), `GEMINI_API_KEY`. `JWT_SECRET`은 자동 생성, `COOKIE_SECURE=true`.
3. 배포 후 `https://<이름>.onrender.com/api/v1/health` 가 `{"status":"ok"}` 인지 확인.

## 3. Vercel (프론트)
1. New Project → 저장소 선택, **Root Directory = `frontend`**.
2. 환경변수 `BACKEND_URL=https://<이름>.onrender.com` (빌드 시점에 rewrites에 반영되므로 변경하면 재배포).

## 무료 플랜 특성 (시연 시 주의)
- Render 무료는 일정 시간 요청이 없으면 슬립 → 첫 요청이 수십 초 걸릴 수 있다. **시연 직전에 health 주소를 한 번 열어 깨워둘 것.**
- 디스크가 휘발성이다. 그래서 업로드 원본은 인덱싱 후 삭제하고 텍스트 청크만 DB에 둔다.
- Supabase 무료 프로젝트는 장기간 미사용 시 일시 중지될 수 있다. 시연 전 대시보드에서 상태를 확인.
- Gemini 무료 티어는 분당·일일 호출 제한이 있다. 앱 쪽에서 문서 크기와 사용자별 호출량을 제한한다 (Day 13).
