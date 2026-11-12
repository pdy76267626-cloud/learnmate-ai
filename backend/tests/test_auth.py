from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import signup


def test_signup_sets_cookie_and_me_works(client):
    r = signup(client)
    assert r.status_code == 201
    assert "password" not in r.text
    assert "httponly" in r.headers["set-cookie"].lower()
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "a@example.com"


def test_duplicate_email_case_insensitive(client):
    assert signup(client, email="a@example.com").status_code == 201
    assert signup(client, email="A@Example.com").status_code == 409


def test_password_not_stored_plaintext(client):
    from sqlalchemy import select

    from app.database.session import SessionLocal
    from app.models import User

    signup(client, password="password123")
    with SessionLocal() as db:
        u = db.scalar(select(User))
        assert u.password_hash != "password123"
        assert u.password_hash.startswith("$argon2")


def test_validation(client):
    assert signup(client, password="short").status_code == 422
    assert signup(client, email="not-an-email").status_code == 422
    assert signup(client, nickname="   ").status_code == 422


def test_login_ok_and_bad_credentials(client):
    signup(client)
    with TestClient(app) as fresh:
        assert fresh.get("/api/v1/auth/me").status_code == 401
        bad = fresh.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrongpass1"})
        assert bad.status_code == 401
        nouser = fresh.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "password123"})
        assert nouser.status_code == 401
        assert bad.json() == nouser.json()  # 계정 존재 여부 노출 방지
        ok = fresh.post("/api/v1/auth/login", json={"email": "A@example.com", "password": "password123"})
        assert ok.status_code == 200
        assert fresh.get("/api/v1/auth/me").status_code == 200


def test_logout_clears_session(client):
    signup(client)
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.clear()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_tampered_or_expired_token_rejected(client, monkeypatch):
    signup(client)
    client.cookies.clear()  # 가입 때 받은 진짜 쿠키가 남아 있으면 라이브러리 버전에 따라 그쪽이 먼저 전송된다
    client.cookies.set("access_token", "garbage.token.value")
    assert client.get("/api/v1/auth/me").status_code == 401

    from app.core import config, security

    monkeypatch.setattr(config.settings, "access_token_minutes", -1)
    import uuid

    expired = security.create_access_token(uuid.uuid4())
    client.cookies.clear()
    client.cookies.set("access_token", expired)
    assert client.get("/api/v1/auth/me").status_code == 401
