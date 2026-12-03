"""비밀번호 재설정 메일 발송. 표준 라이브러리만 쓰므로 추가 패키지가 필요 없다.

발송 방식 (위에서부터 먼저 설정된 것을 쓴다)
1. Brevo HTTP API (BREVO_API_KEY): 443 포트(HTTPS)로 보낸다. Render 무료 플랜은 SMTP 포트(25/465/587)를 막아서 배포에서는 이 방식이 필요하다.
2. SMTP (SMTP_HOST ...): 내 컴퓨터 등 포트가 열린 곳에서 쓴다.
3. 둘 다 없으면 메일을 보내지 않고 링크를 서버 로그에만 남긴다 -> 내 컴퓨터에서 메일 없이 테스트할 수 있다.
"""

import json
import logging
import smtplib
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

from app.core.config import settings

log = logging.getLogger("learnmate.mail")


def email_reset_available() -> bool:
    """이메일 재설정을 쓸 수 있는가. 메일 설정이 있거나, 개발 환경(링크를 로그에 남김)이면 True.
    배포(HTTPS)인데 메일 설정이 없으면 False -> 링크가 로그에 남지도 않고, 화면에서도 이 방법을 숨긴다."""
    configured = bool(settings.brevo_api_key or settings.smtp_host)
    return configured or not settings.cookie_secure


def build_reset_link(token: str) -> str:
    return f"{settings.app_base_url.rstrip('/')}/reset-password?token={token}"


_SUBJECT = "[LearnMate AI] 비밀번호 재설정 안내"


def _body(link: str) -> str:
    return (
        "비밀번호 재설정을 요청하셨습니다.\n\n"
        f"아래 링크에서 새 비밀번호를 설정하세요. (링크는 {settings.reset_token_minutes}분 동안, 한 번만 쓸 수 있습니다)\n\n"
        f"{link}\n\n"
        "요청하지 않으셨다면 이 메일을 무시하셔도 됩니다. 비밀번호는 바뀌지 않습니다.\n"
    )


def _send_via_brevo(to: str, link: str) -> None:
    name, address = parseaddr(settings.mail_from)
    payload = {
        "sender": {"name": name or "LearnMate AI", "email": address},
        "to": [{"email": to}],
        "subject": _SUBJECT,
        "textContent": _body(link),
    }
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode(),
        headers={"api-key": settings.brevo_api_key, "content-type": "application/json", "accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15):
            pass
    except Exception:  # noqa: BLE001 - 응답 본문에 키가 섞일 일은 없지만, 어떤 실패든 로그에만 남긴다
        log.exception("비밀번호 재설정 메일 발송 실패(Brevo)")


def send_password_reset_email(to: str, token: str) -> None:
    """예외를 밖으로 던지지 않는다 (메일 서버 장애가 '계정이 있는지'를 드러내거나 요청을 실패시키면 안 된다)."""
    link = build_reset_link(token)
    if settings.brevo_api_key:
        _send_via_brevo(to, link)
        return
    if not settings.smtp_host:
        log.warning("[개발용] SMTP 미설정 - 비밀번호 재설정 링크(%s): %s", to, link)
        return
    msg = EmailMessage()
    msg["Subject"] = _SUBJECT
    msg["From"] = settings.mail_from or settings.smtp_user
    msg["To"] = to
    msg.set_content(_body(link))
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except Exception:  # noqa: BLE001 - 어떤 실패든 서버 로그에만 남긴다
        log.exception("비밀번호 재설정 메일 발송 실패")
