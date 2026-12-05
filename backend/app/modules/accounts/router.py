from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.orm import Session

from app.core.enums import ActiveStatus, Role
from app.core.http import ApiError, EntityId, Page, Paging, paging
from app.db.session import DB
from app.modules.accounts.models import AppUser, UserRole
from app.modules.accounts.schemas import PasswordUpdate, ProfileUpdate, SignIn, SignUp, UserAccess, UserView
from app.modules.accounts.security import (
    BrowserToken,
    CurrentUser,
    OrganizerUser,
    clear_login_cookie,
    dummy_password_hash,
    issue_session,
    passwords,
    revoke_session,
    revoke_user_sessions,
    set_login_cookie,
)

auth = APIRouter(prefix="/auth", tags=["auth"])
users = APIRouter(prefix="/users", tags=["users"])


def find_by_email(db: Session, email: str, *, lock: bool = False) -> AppUser | None:
    query = select(AppUser).where(func.lower(AppUser.email) == email)
    return db.scalar(query.with_for_update() if lock else query)


@auth.post("/register", response_model=UserView, status_code=status.HTTP_201_CREATED)
def register(payload: SignUp, request: Request, response: Response, db: DB, previous: BrowserToken):
    if find_by_email(db, payload.email) is not None:
        raise ApiError(409, "email_taken", "這個電子郵件已註冊。")
    user = AppUser(
        user_name=payload.user_name,
        email=payload.email,
        password_hash=passwords.hash(payload.password),
        status=ActiveStatus.ACTIVE,
        role_assignments=[UserRole(role=Role.CUSTOMER)],
    )
    db.add(user)
    db.flush()
    settings = request.app.state.settings
    token = issue_session(db, settings, user.user_id, previous)
    db.commit()
    set_login_cookie(response, settings, token)
    return user


@auth.post("/login", response_model=UserView)
def login(payload: SignIn, request: Request, response: Response, db: DB, previous: BrowserToken):
    user = find_by_email(db, payload.email, lock=True)
    credential = user.password_hash if user is not None else dummy_password_hash()
    if not passwords.verify(payload.password, credential) or user is None or user.status != ActiveStatus.ACTIVE:
        raise ApiError(401, "invalid_credentials", "電子郵件或密碼不正確，或帳號已停用。")
    settings = request.app.state.settings
    token = issue_session(db, settings, user.user_id, previous)
    db.commit()
    set_login_cookie(response, settings, token)
    return user


@auth.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DB, token: BrowserToken):
    settings = request.app.state.settings
    revoke_session(db, settings, token)
    db.commit()
    clear_login_cookie(response, settings)


@users.get("/me", response_model=UserView)
def read_profile(user: CurrentUser):
    return user


@users.patch("/me", response_model=UserView)
def update_profile(payload: ProfileUpdate, user: CurrentUser, db: DB):
    if payload.email is not None and payload.email != user.email:
        db.refresh(user, with_for_update=True)
        if user.status != ActiveStatus.ACTIVE:
            raise ApiError(401, "authentication_required", "請先登入。")
        if not payload.current_password or not passwords.verify(payload.current_password, user.password_hash):
            raise ApiError(422, "wrong_password", "變更登入信箱前，請輸入正確的目前密碼。")
        user.email = payload.email
    user.user_name = payload.user_name
    db.commit()
    return user


@users.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordUpdate, request: Request, response: Response, user: CurrentUser, db: DB):
    # Re-read under the row lock before comparing the old password.
    db.refresh(user, with_for_update=True)
    if user.status != ActiveStatus.ACTIVE:
        raise ApiError(401, "authentication_required", "請先登入。")
    if not passwords.verify(payload.current_password, user.password_hash):
        raise ApiError(422, "wrong_password", "目前密碼有誤。")
    user.password_hash = passwords.hash(payload.new_password)
    revoke_user_sessions(db, user.user_id)
    settings = request.app.state.settings
    token = issue_session(db, settings, user.user_id)
    db.commit()
    set_login_cookie(response, settings, token)


@users.get("", response_model=Page[UserView])
def list_users(
    db: DB,
    organizer: OrganizerUser,
    page: Annotated[Paging, Depends(paging)],
    q: Annotated[str, Query(max_length=100)] = "",
):
    query = select(AppUser)
    if term := q.strip():
        query = query.where(or_(
            AppUser.email.icontains(term, autoescape=True),
            AppUser.user_name.icontains(term, autoescape=True),
        ))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.order_by(AppUser.user_id).offset(page.offset).limit(page.page_size)).all()
    return Page[UserView](items=items, total=total, **page.model_dump())


@users.get("/{user_id}", response_model=UserView)
def get_user(user_id: EntityId, db: DB, organizer: OrganizerUser):
    user = db.get(AppUser, user_id)
    if user is None:
        raise ApiError(404, "user_not_found", "找不到這個帳號。")
    return user


@users.patch("/{user_id}/access", response_model=UserView)
def update_access(user_id: EntityId, payload: UserAccess, db: DB, organizer: OrganizerUser):
    # Serialize admin changes when checking the last active Organizer.
    db.execute(text("SELECT pg_advisory_xact_lock(1490373120)"))
    db.refresh(organizer)
    if organizer.status != ActiveStatus.ACTIVE or Role.ORGANIZER not in organizer.roles:
        raise ApiError(403, "role_required", "你的帳號沒有此操作的權限。")
    user = db.get(AppUser, user_id, with_for_update=True, populate_existing=True)
    if user is None:
        raise ApiError(404, "user_not_found", "找不到這個帳號。")
    is_organizer = user.status == ActiveStatus.ACTIVE and Role.ORGANIZER in user.roles
    remains_organizer = payload.status == ActiveStatus.ACTIVE and Role.ORGANIZER in payload.roles
    if is_organizer and not remains_organizer:
        others = db.scalar(select(func.count()).select_from(AppUser).join(UserRole).where(and_(
            AppUser.user_id != user_id,
            AppUser.status == ActiveStatus.ACTIVE,
            UserRole.role == Role.ORGANIZER,
        )))
        if not others:
            raise ApiError(409, "last_organizer", "系統至少須保留一位啟用中的主辦人員。")
    existing = {item.role: item for item in user.role_assignments}
    user.role_assignments[:] = [
        existing[role] if role in existing else UserRole(role=role)
        for role in sorted(payload.roles)
    ]
    user.status = payload.status
    if payload.status == ActiveStatus.INACTIVE:
        revoke_user_sessions(db, user.user_id)
    db.commit()
    return user
