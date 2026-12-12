import hmac
from secrets import token_urlsafe
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request, Response
from fastapi.security import APIKeyCookie
from pwdlib import PasswordHash
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import COOKIE_NAME, SESSION_SECONDS, Settings
from app.core.enums import ActiveStatus, Role
from app.core.http import ApiError
from app.db.session import DB
from app.modules.accounts.models import AppUser, AuthSession

passwords = PasswordHash.recommended()
cookie = APIKeyCookie(name=COOKIE_NAME, auto_error=False)
BrowserToken = Annotated[str | None, Depends(cookie)]


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    return passwords.hash("authentication-dummy-password")


def _token_digest(settings: Settings, token: str | None) -> str | None:
    # A 32-byte URL-safe token is 43 characters without padding.
    if token is None or len(token) != 43 or not token.isascii():
        return None
    return hmac.digest(settings.secret.encode(), token.encode("ascii"), "sha256").hex()


def issue_session(db: Session, settings: Settings, user_id: int, previous_token: str | None = None) -> str:
    previous = _token_digest(settings, previous_token)
    expired = AuthSession.expires_at <= func.now()
    db.execute(delete(AuthSession).where(
        AuthSession.user_id == user_id,
        or_(expired, AuthSession.token_digest == previous) if previous else expired
    ))
    token = token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(seconds=SESSION_SECONDS)
    db.add(AuthSession(token_digest=_token_digest(settings, token), user_id=user_id, expires_at=expires))
    return token


def revoke_session(db: Session, settings: Settings, token: str | None) -> None:
    if digest := _token_digest(settings, token):
        db.execute(delete(AuthSession).where(AuthSession.token_digest == digest))


def revoke_user_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


def set_login_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_SECONDS, httponly=True,
        secure=settings.cookie_secure, samesite="lax", path="/",
    )
    response.headers["Cache-Control"] = "no-store"


def clear_login_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        COOKIE_NAME, path="/", httponly=True, secure=settings.cookie_secure, samesite="lax",
    )


def optional_user(
    request: Request, db: DB, token: BrowserToken
) -> AppUser | None:
    digest = _token_digest(request.app.state.settings, token)
    if digest is None:
        return None
    return db.scalar(
        select(AppUser).join(AuthSession, AuthSession.user_id == AppUser.user_id)
        .where(
            AuthSession.token_digest == digest,
            AuthSession.expires_at > func.now(),
            AppUser.status == ActiveStatus.ACTIVE,
        )
    )


OptionalUser = Annotated[AppUser | None, Depends(optional_user)]


def require_user(user: OptionalUser) -> AppUser:
    if user is None:
        raise ApiError(401, "authentication_required", "請先登入。")
    return user


CurrentUser = Annotated[AppUser, Depends(require_user)]


def check_roles(user: AppUser | None, *roles: Role) -> AppUser:
    user = require_user(user)
    if not any(role in user.roles for role in roles):
        raise ApiError(403, "role_required", "你的帳號沒有此操作的權限。")
    return user


def require_roles(*roles: Role):
    def dependency(user: CurrentUser) -> AppUser:
        return check_roles(user, *roles)

    return dependency


OrganizerUser = Annotated[AppUser, Depends(require_roles(Role.ORGANIZER))]


def require_owner(user: AppUser, owner_user_id: int) -> None:
    if user.user_id != owner_user_id:
        raise ApiError(403, "not_resource_owner", "此資料屬於其他帳號。")
