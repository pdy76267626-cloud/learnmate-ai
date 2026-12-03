import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from app.core.config import settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerificationError:
        return False


def create_access_token(user_id: uuid.UUID, version: int = 0) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "v": version,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_payload(token: str) -> tuple[uuid.UUID, int] | None:
    """(사용자 id, 토큰 버전). 버전이 없는 예전 토큰은 0으로 본다."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return uuid.UUID(payload["sub"]), int(payload.get("v", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def decode_access_token(token: str) -> uuid.UUID | None:
    decoded = decode_access_payload(token)
    return decoded[0] if decoded else None


# ── 비밀번호 재설정 토큰 · 복구 코드 ─────────────────────────────
# 둘 다 추측이 불가능한 긴 무작위 값이라 느린 해시(argon2)가 필요 없고, 빠른 SHA-256 해시만 저장한다.
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 0/O, 1/I 처럼 헷갈리는 글자 제외


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_reset_token() -> tuple[str, str]:
    """(메일에 넣을 원문 토큰, DB에 저장할 해시)"""
    raw = secrets.token_urlsafe(32)
    return raw, sha256_hex(raw)


def new_recovery_code() -> tuple[str, str]:
    """(사용자에게 한 번 보여 줄 코드 XXXX-XXXX-XXXX-XXXX, DB에 저장할 해시). 약 80비트."""
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(16))
    code = "-".join(raw[i : i + 4] for i in range(0, 16, 4))
    return code, sha256_hex(raw)


def recovery_code_matches(code: str, stored_hash: str | None) -> bool:
    """대소문자·하이픈·공백은 무시하고 비교한다."""
    if not stored_hash:
        return False
    normalized = "".join(ch for ch in code.upper() if ch.isalnum())
    return hmac.compare_digest(sha256_hex(normalized), stored_hash)
