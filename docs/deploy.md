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
4. 복사한 문자열(`postgresql://postgres.<ref>:<비밀번호>@<host>:5432/postgres`)을 그대로 `DATABASE_URL`에 넣으면 된다.
   앱이 `postgresql+psycopg://` 형식으로 자동 변환한다.
   - 비밀번호에 `@ : / # ?` 같은 특수문자가 있으면 URL 인코딩이 필요하다 (예: `@` → `%40`). 번거로우면 Supabase에서 비밀번호를 영문·숫자로만 다시 설정한다.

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

## 배포 후 점검 체크리스트
1. `/api/v1/health` 가 `{"status":"ok"}` (Render 첫 호출은 수십 초 걸릴 수 있음).
2. Vercel 주소에서 회원가입 → 로그인 (쿠키가 HTTPS에서 유지되는지).
3. 작은 텍스트/PDF 업로드 → "처리 중" → "완료".
4. 질문 1개, 요약, 문제 생성, 풀이·채점.
5. Render 로그에 `Waiting for application startup` 뒤 멈춤이 없는지 (DB 연결 문자열 오류면 10초 안에 오류 메시지가 나온다).

## 알려진 위험 (실제 배포로 확인 필요)
- Vercel을 거치는 프록시는 요청 본문 크기·응답 시간 제한이 있을 수 있다. 큰 PDF 업로드가 실패하면 작은 파일로 시연하거나, 업로드만 Render 주소로 직접 보내는 방식을 검토한다.
- Supabase pooler(트랜잭션 모드)는 일부 기능과 맞지 않을 수 있어 **Session pooler**를 쓴다.

## 비밀번호 찾기 메일 설정 (선택)

가입한 사람이 비밀번호를 잊었을 때 쓰는 기능은 두 가지다.

- **복구 코드**: 가입할 때 한 번 보여 주는 코드. 메일 설정이 없어도 항상 동작한다.
- **이메일 재설정 링크**: 서버가 "보내는 메일 계정"을 하나 가지고 있어야 한다. 설정이 없으면 메일은 가지 않고, 링크가 **서버 로그에만** 찍힌다(내 컴퓨터에서 테스트할 때 편하다).

> **Render 무료 플랜은 SMTP 포트(25/465/587)가 막혀 있어** Gmail SMTP 같은 방식은 배포에서 동작하지 않는다. 그래서 HTTPS로 보내는 **Brevo**(무료 하루 300통)를 쓴다.

1. https://www.brevo.com 가입(무료).
2. **Senders, Domains & Dedicated IPs → Senders** 에서 보내는 사람 이메일(내 이메일)을 추가하고, 받은 인증 메일의 코드를 입력해 인증한다.
3. 오른쪽 위 메뉴 **SMTP & API → API Keys** 에서 새 키를 만들어 복사한다. (이 키는 비밀번호와 같다. GitHub에 올리지 말 것)
4. Render → 서비스 → Environment 에 추가하고 저장(자동 재배포):

| 키 | 값 |
|---|---|
| `BREVO_API_KEY` | 위에서 복사한 키 |
| `MAIL_FROM` | `LearnMate AI <2번에서 인증한 이메일>` |
| `APP_BASE_URL` | 프론트 주소. 예) `https://learnmate-ai.vercel.app` (메일 속 링크가 이 주소로 만들어진다) |

주의
- `MAIL_FROM` 의 이메일은 2번에서 인증한 주소와 같아야 한다.
- Gmail 같은 개인 주소로 보내면 받는 쪽에서 스팸함으로 갈 수 있다. 메일이 안 보이면 스팸함을 확인한다. 실제 서비스라면 내 도메인을 인증해서 쓴다.
- 같은 이메일로는 한 시간에 3번, 전체 30번까지만 요청할 수 있다(무료 한도 보호).
- 설정을 비운 채로 배포하면 재설정 링크가 Render 로그에 남는다. 로그를 볼 수 있는 사람이 그 링크로 남의 계정을 바꿀 수 있으니, 배포에서는 꼭 설정하거나 복구 코드만 쓰게 안내한다.
- (참고) 내 컴퓨터처럼 SMTP 포트가 열린 곳에서는 `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` 로도 보낼 수 있다.

## 첫 접속이 느릴 때 (서버 깨우기)

Render 무료 플랜은 15분 동안 요청이 없으면 서버가 잠들고, 다음 첫 접속이 30~60초 걸린다. 서비스 코드의 문제가 아니라 무료 플랜의 성질이다.

- 로그인·가입 화면을 열면 서버를 미리 깨우는 요청을 보낸다(입력하는 동안 깨어난다). 응답이 4초 넘게 걸리면 "서버를 깨우는 중" 안내가 뜬다.
- 아예 안 자게 하려면 `.github/workflows/keep-alive.yml` 을 쓴다. 저장소 Settings > Secrets and variables > Actions > **Variables** 에 `KEEPALIVE_URL` 을 만들고 값은 `https://<내 render 주소>/api/v1/health/db` 로 한다. 10분마다 서버와 DB를 함께 깨운다.
- GitHub 예약 실행이 불안하면 UptimeRobot(무료)에 같은 주소를 5분 간격으로 등록해도 된다.
- 무료 플랜은 한 달 750시간이라 서비스 하나를 계속 켜 두는 것은 가능하다.

## 보안 점검표 (이 프로젝트 기준)

| 항목 | 현재 상태 |
|---|---|
| 비밀번호 저장 | argon2 해시 (원문·복호화 가능한 암호화 아님) |
| 로그인 쿠키 | httpOnly, SameSite=Lax, 배포에서는 Secure. 비밀번호를 바꾸면 이전 쿠키 전부 무효 |
| 비밀번호 재설정 링크 | 무작위 토큰의 해시만 저장, 30분 유효, 1회용, 새 요청 시 이전 링크 폐기 |
| 복구 코드 | 해시만 저장, 쓰면 새 코드로 교체, 시도 횟수 제한 |
| 계정 존재 여부 | 로그인·비밀번호 찾기 모두 같은 응답/문구 |
| 전송 구간 | Vercel·Render·Supabase 모두 HTTPS |
| 기본 JWT 비밀키 | 배포 설정(COOKIE_SECURE=true)에서 기본값이면 서버가 시작하지 않음 |
| 브라우저 보안 헤더 | nosniff, X-Frame-Options, Referrer-Policy 적용 |
| 업로드한 자료 | DB·파일에 평문 저장(검색 기능 때문). Supabase 저장소 암호화(디스크 단위)는 제공사가 처리. 앱 단위 암호화는 하지 않음 |
