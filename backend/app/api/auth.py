from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.ratelimit import check_keyed_limit
from app.core.security import (
    create_access_token,
    hash_password,
    new_recovery_code,
    new_reset_token,
    recovery_code_matches,
    sha256_hex,
    verify_password,
)
from app.database.session import get_db
from app.models import PasswordResetToken, User
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageOut,
    PasswordConfirmRequest,
    RecoveryCodeOut,
    RecoveryResetRequest,
    ResetPasswordRequest,
    SignupRequest,
    SignupResponse,
    UserOut,
)
from app.services.mailer import email_reset_available, send_password_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])

# 존재하지 않는 계정과 비밀번호 오류의 응답 시간을 비슷하게 맞추기 위한 더미 해시
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def _set_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        settings.cookie_name,
        create_access_token(user.id, user.token_version or 0),
        max_age=settings.access_token_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 가입된 이메일입니다.")
    code, code_hash = new_recovery_code()
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
        recovery_code_hash=code_hash,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # 동시 가입 경합
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 가입된 이메일입니다.")
    _set_cookie(response, user)
    return SignupResponse.model_validate({**UserOut.model_validate(user).model_dump(), "recovery_code": code})


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "이메일 또는 비밀번호가 올바르지 않습니다.")
    _set_cookie(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    response.delete_cookie(settings.cookie_name, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


# ── 비밀번호 찾기 ────────────────────────────────────────────────
# 이 서비스는 이메일이 곧 아이디라서 '아이디 찾기'는 따로 없다.
_RESET_ACCEPTED = "입력하신 이메일로 가입된 계정이 있다면, 재설정 링크를 보냈습니다. 메일함(스팸함 포함)을 확인해 주세요."
_RESET_FAILED = "링크가 올바르지 않거나 만료되었습니다. 비밀번호 찾기를 다시 진행해 주세요."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _apply_new_password(db: Session, user: User, new_password: str) -> None:
    """비밀번호 교체 + 기존 로그인 전부 무효화(token_version +1) + 남은 재설정 링크 폐기."""
    user.password_hash = hash_password(new_password)
    user.token_version = (user.token_version or 0) + 1
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))


@router.get("/features")
def auth_features():
    """로그인 전 화면이 어떤 비밀번호 찾기 방법을 보여 줄지 정한다 (복구 코드는 항상 가능)."""
    return {"email_reset": email_reset_available()}


@router.post("/forgot-password", response_model=MessageOut)
def forgot_password(
    body: ForgotPasswordRequest, background: BackgroundTasks, db: Session = Depends(get_db)
):
    """가입 여부와 상관없이 항상 같은 응답을 준다 (계정 존재 여부 노출 방지)."""
    if not email_reset_available():
        # 메일을 보낼 수 없는 배포 환경: 토큰을 만들지 않고, 복구 코드를 쓰라고 알려 준다
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "이메일 재설정은 현재 사용할 수 없습니다. '복구 코드로' 탭에서 비밀번호를 다시 설정해 주세요.",
        )
    email = body.email.lower()
    # 같은 주소로 반복 요청해 메일함을 채우거나 무료 메일 한도를 소진하는 것을 막는다
    check_keyed_limit("forgot-email", email, 3, 3600, "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.")
    check_keyed_limit("forgot-all", "all", 30, 3600, "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.")
    user = db.scalar(select(User).where(User.email == email))
    if user:
        db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
        raw, token_hash = new_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=_now() + timedelta(minutes=settings.reset_token_minutes),
            )
        )
        db.commit()
        background.add_task(send_password_reset_email, user.email, raw)  # 응답을 기다리지 않고 발송
    return MessageOut(message=_RESET_ACCEPTED)


@router.post("/reset-password", response_model=MessageOut)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == sha256_hex(body.token))
    )
    if row is None or row.used_at is not None or row.expires_at < _now():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _RESET_FAILED)
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _RESET_FAILED)
    _apply_new_password(db, user, body.new_password)  # 토큰 행도 함께 삭제되므로 재사용 불가
    db.commit()
    return MessageOut(message="비밀번호를 바꿨습니다. 새 비밀번호로 로그인해 주세요.")


@router.post("/reset-with-recovery", response_model=RecoveryCodeOut)
def reset_with_recovery(body: RecoveryResetRequest, db: Session = Depends(get_db)):
    """복구 코드로 비밀번호 재설정. 코드는 한 번 쓰면 폐기되고 새 코드가 발급된다."""
    email = body.email.lower()
    check_keyed_limit(
        "recovery-email", email, 5, 900, "시도가 너무 많습니다. 15분 후 다시 시도해 주세요."
    )  # 코드 무작위 대입 방지
    user = db.scalar(select(User).where(User.email == email))
    if not user or not recovery_code_matches(body.recovery_code, user.recovery_code_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "이메일 또는 복구 코드가 올바르지 않습니다.")
    _apply_new_password(db, user, body.new_password)
    new_code, new_hash = new_recovery_code()
    user.recovery_code_hash = new_hash
    db.commit()
    return RecoveryCodeOut(recovery_code=new_code)


# ── 로그인한 상태에서 하는 계정 관리 ─────────────────────────────
@router.post("/change-password", response_model=MessageOut)
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_keyed_limit("change-pw", str(user.id), 5, 900, "시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "현재 비밀번호가 올바르지 않습니다.")
    _apply_new_password(db, user, body.new_password)
    db.commit()
    _set_cookie(response, user)  # 이 기기는 새 버전 쿠키로 로그인 유지, 다른 기기는 로그아웃됨
    return MessageOut(message="비밀번호를 바꿨습니다. 다른 기기에서는 다시 로그인해야 합니다.")


@router.post("/recovery-code", response_model=RecoveryCodeOut)
def regenerate_recovery_code(
    body: PasswordConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """복구 코드를 새로 만든다 (이전 코드는 즉시 무효). 비밀번호를 한 번 더 확인한다."""
    check_keyed_limit("recovery-new", str(user.id), 5, 900, "시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "비밀번호가 올바르지 않습니다.")
    code, code_hash = new_recovery_code()
    user.recovery_code_hash = code_hash
    db.commit()
    return RecoveryCodeOut(recovery_code=code)
