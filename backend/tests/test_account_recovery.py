from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.session import SessionLocal
from app.main import app
from app.models import PasswordResetToken, User
from tests.conftest import signup


@pytest.fixture()
def outbox(monkeypatch):
    """보낸 메일을 가로채서 (받는 사람, 토큰) 목록으로 모은다."""
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr("app.api.auth.send_password_reset_email", lambda to, token: sent.append((to, token)))
    return sent


def login(email="a@example.com", password="password123"):
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
    return c, r


# ── 가입 시 복구 코드 ────────────────────────────────────────────
def test_signup_returns_recovery_code_once_and_stores_only_hash(client):
    r = signup(client)
    code = r.json()["recovery_code"]
    assert len(code.replace("-", "")) == 16
    with SessionLocal() as db:
        u = db.scalar(select(User))
        assert u.recovery_code_hash and code not in u.recovery_code_hash
        assert len(u.recovery_code_hash) == 64
    # 로그인 응답에는 코드가 없다
    _, r2 = login()
    assert "recovery_code" not in r2.json()


# ── 이메일 재설정 링크 ───────────────────────────────────────────
def test_forgot_password_same_response_for_unknown_email(client, outbox):
    signup(client)
    known = client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert [to for to, _ in outbox] == ["a@example.com"]  # 없는 계정에는 메일이 가지 않는다


def test_reset_with_emailed_token_changes_password_and_is_single_use(client, outbox):
    signup(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "A@Example.com"})
    token = outbox[0][1]
    with SessionLocal() as db:  # 토큰 원문은 DB에 없다
        assert all(token not in row.token_hash for row in db.scalars(select(PasswordResetToken)))
    ok = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "brand-new-pass1"})
    assert ok.status_code == 200
    assert login(password="password123")[1].status_code == 401
    assert login(password="brand-new-pass1")[1].status_code == 200
    again = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "another-pass12"})
    assert again.status_code == 400
    assert login(password="brand-new-pass1")[1].status_code == 200  # 재사용 시도가 비밀번호를 바꾸지 않았다


def test_reset_rejects_wrong_and_expired_token(client, outbox):
    signup(client)
    bad = client.post("/api/v1/auth/reset-password", json={"token": "x" * 40, "new_password": "brand-new-pass1"})
    assert bad.status_code == 400
    client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    with SessionLocal() as db:
        row = db.scalar(select(PasswordResetToken))
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    expired = client.post("/api/v1/auth/reset-password", json={"token": outbox[0][1], "new_password": "brand-new-pass1"})
    assert expired.status_code == 400
    assert login(password="password123")[1].status_code == 200


def test_new_request_invalidates_previous_link(client, outbox):
    signup(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    first, second = outbox[0][1], outbox[1][1]
    r1 = client.post("/api/v1/auth/reset-password", json={"token": first, "new_password": "brand-new-pass1"})
    assert r1.status_code == 400
    r2 = client.post("/api/v1/auth/reset-password", json={"token": second, "new_password": "brand-new-pass1"})
    assert r2.status_code == 200


def test_forgot_password_is_rate_limited_per_email(client, outbox):
    signup(client)
    codes = [client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert len(outbox) == 3


def test_password_validation_on_reset(client, outbox):
    signup(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    short = client.post("/api/v1/auth/reset-password", json={"token": outbox[0][1], "new_password": "short"})
    assert short.status_code == 422


# ── 복구 코드 ────────────────────────────────────────────────────
def test_reset_with_recovery_code_rotates_code(client):
    code = signup(client).json()["recovery_code"]
    sloppy = code.lower().replace("-", " ")  # 소문자·공백이 섞여도 통과
    r = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "A@example.com", "recovery_code": sloppy, "new_password": "brand-new-pass1"},
    )
    assert r.status_code == 200
    new_code = r.json()["recovery_code"]
    assert new_code != code
    assert login(password="brand-new-pass1")[1].status_code == 200
    reuse = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "a@example.com", "recovery_code": code, "new_password": "yet-another-pass1"},
    )
    assert reuse.status_code == 400  # 한 번 쓴 코드는 폐기


def test_recovery_failures_look_the_same_and_are_limited(client):
    signup(client)
    wrong = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "a@example.com", "recovery_code": "AAAA-BBBB-CCCC-DDDD", "new_password": "brand-new-pass1"},
    )
    unknown = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "ghost@example.com", "recovery_code": "AAAA-BBBB-CCCC-DDDD", "new_password": "brand-new-pass1"},
    )
    assert wrong.status_code == unknown.status_code == 400
    assert wrong.json() == unknown.json()
    statuses = [
        client.post(
            "/api/v1/auth/reset-with-recovery",
            json={"email": "a@example.com", "recovery_code": f"AAAA-BBBB-CCCC-{i:04d}", "new_password": "brand-new-pass1"},
        ).status_code
        for i in range(6)
    ]
    assert statuses[-1] == 429  # 무작위 대입은 횟수 제한에 걸린다


# ── 세션 무효화 · 계정 관리 ──────────────────────────────────────
def test_password_reset_logs_out_existing_sessions(client, outbox):
    signup(client)
    assert client.get("/api/v1/auth/me").status_code == 200
    client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    client.post("/api/v1/auth/reset-password", json={"token": outbox[0][1], "new_password": "brand-new-pass1"})
    assert client.get("/api/v1/auth/me").status_code == 401  # 이전 쿠키는 더 이상 유효하지 않다
    fresh, r = login(password="brand-new-pass1")
    assert r.status_code == 200 and fresh.get("/api/v1/auth/me").status_code == 200


def test_change_password_keeps_this_device_but_logs_out_others(client):
    signup(client)
    other, _ = login()
    bad = client.post("/api/v1/auth/change-password", json={"current_password": "wrong-pass12", "new_password": "brand-new-pass1"})
    assert bad.status_code == 400
    ok = client.post("/api/v1/auth/change-password", json={"current_password": "password123", "new_password": "brand-new-pass1"})
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert other.get("/api/v1/auth/me").status_code == 401


def test_change_password_requires_login():
    with TestClient(app) as anon:
        r = anon.post("/api/v1/auth/change-password", json={"current_password": "x" * 8, "new_password": "brand-new-pass1"})
        assert r.status_code == 401


def test_regenerate_recovery_code_needs_password_and_voids_old_code(client):
    old = signup(client).json()["recovery_code"]
    assert client.post("/api/v1/auth/recovery-code", json={"password": "wrong-pass12"}).status_code == 400
    new = client.post("/api/v1/auth/recovery-code", json={"password": "password123"}).json()["recovery_code"]
    assert new != old
    fail = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "a@example.com", "recovery_code": old, "new_password": "brand-new-pass1"},
    )
    assert fail.status_code == 400
    ok = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "a@example.com", "recovery_code": new, "new_password": "brand-new-pass1"},
    )
    assert ok.status_code == 200


def test_legacy_token_without_version_still_works(client):
    """버전 정보가 없는 예전 쿠키(배포 전에 발급)도 비밀번호를 바꾸기 전까지는 유효하다."""
    import jwt

    from app.core.config import settings

    uid = signup(client).json()["id"]
    now = datetime.now(timezone.utc)
    old = jwt.encode({"sub": uid, "iat": now, "exp": now + timedelta(hours=1)}, settings.jwt_secret, algorithm="HS256")
    c = TestClient(app)
    c.cookies.set(settings.cookie_name, old)
    assert c.get("/api/v1/auth/me").status_code == 200


def test_health_db(client):
    r = client.get("/api/v1/health/db")
    assert r.status_code == 200 and r.json()["db"] == "ok"


def test_mailer_logs_link_when_smtp_not_configured(caplog, monkeypatch):
    from app.services import mailer

    monkeypatch.setattr("app.services.mailer.settings.smtp_host", "")
    with caplog.at_level("WARNING", logger="learnmate.mail"):
        mailer.send_password_reset_email("a@example.com", "TOKEN123")
    assert "reset-password?token=TOKEN123" in caplog.text


def test_mailer_survives_smtp_failure(monkeypatch):
    from app.services import mailer

    monkeypatch.setattr("app.services.mailer.settings.smtp_host", "smtp.invalid")
    monkeypatch.setattr("app.services.mailer.smtplib.SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    mailer.send_password_reset_email("a@example.com", "TOKEN123")  # 예외가 밖으로 나오지 않는다


def test_mailer_uses_brevo_https_api_when_key_set(monkeypatch):
    import json

    from app.services import mailer

    monkeypatch.setattr("app.services.mailer.settings.brevo_api_key", "KEY123")
    monkeypatch.setattr("app.services.mailer.settings.mail_from", "LearnMate AI <me@example.com>")
    monkeypatch.setattr("app.services.mailer.settings.smtp_host", "smtp.should-not-be-used")
    sent = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        sent["url"], sent["key"], sent["body"] = req.full_url, req.headers["Api-key"], json.loads(req.data)
        return Resp()

    monkeypatch.setattr("app.services.mailer.urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr("app.services.mailer.smtplib.SMTP", lambda *a, **k: (_ for _ in ()).throw(AssertionError("SMTP 사용 금지")))
    mailer.send_password_reset_email("user@example.com", "TOKEN123")
    assert sent["url"] == "https://api.brevo.com/v3/smtp/email" and sent["key"] == "KEY123"
    assert sent["body"]["sender"] == {"name": "LearnMate AI", "email": "me@example.com"}
    assert sent["body"]["to"] == [{"email": "user@example.com"}]
    assert "reset-password?token=TOKEN123" in sent["body"]["textContent"]


def test_brevo_failure_does_not_raise_or_leak_key(monkeypatch, caplog):
    from app.services import mailer

    monkeypatch.setattr("app.services.mailer.settings.brevo_api_key", "SECRETKEY")
    monkeypatch.setattr("app.services.mailer.settings.mail_from", "me@example.com")
    monkeypatch.setattr("app.services.mailer.urllib.request.urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    with caplog.at_level("ERROR", logger="learnmate.mail"):
        mailer.send_password_reset_email("user@example.com", "TOKEN123")
    assert "SECRETKEY" not in caplog.text


def test_email_reset_hidden_and_blocked_when_production_without_mail(client, outbox, monkeypatch):
    """배포(HTTPS)인데 메일 설정이 없으면: 화면에서 이메일 방법을 숨기고, 요청도 거절하며, 토큰을 만들지 않는다."""
    signup(client)
    monkeypatch.setattr("app.services.mailer.settings.cookie_secure", True)
    monkeypatch.setattr("app.services.mailer.settings.brevo_api_key", "")
    monkeypatch.setattr("app.services.mailer.settings.smtp_host", "")
    assert client.get("/api/v1/auth/features").json() == {"email_reset": False}
    r = client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    assert r.status_code == 503 and "복구 코드" in r.json()["detail"]
    assert outbox == []
    with SessionLocal() as db:
        assert db.scalar(select(PasswordResetToken)) is None
    # 복구 코드 방식은 그대로 쓸 수 있다
    code = client.post("/api/v1/auth/recovery-code", json={"password": "password123"}).json()["recovery_code"]
    ok = client.post(
        "/api/v1/auth/reset-with-recovery",
        json={"email": "a@example.com", "recovery_code": code, "new_password": "brand-new-pass1"},
    )
    assert ok.status_code == 200


def test_email_reset_shown_when_mail_configured_in_production(client, monkeypatch):
    monkeypatch.setattr("app.services.mailer.settings.cookie_secure", True)
    monkeypatch.setattr("app.services.mailer.settings.brevo_api_key", "KEY")
    assert client.get("/api/v1/auth/features").json() == {"email_reset": True}
