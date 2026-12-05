from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import COOKIE_NAME
from app.db.models import AppUser, AuthSession
from app.main import create_app
from app.seed import DEMO_PASSWORD
from conftest import sign_in


def test_guest_visibility_and_registration(client, db_engine):
    public = client.get("/api/v1/markets").json()
    assert public["total"] == 5
    assert {item["status"] for item in public["items"]} == {"Applying", "Ready", "Ongoing", "Finished", "Cancelled"}
    assert client.get("/api/v1/markets?internal=true").status_code == 401
    assert client.get("/api/v1/venues").status_code == 401

    signup = {"email": "  New.User@Example.com ", "user_name": "新會員", "password": "TestingPassword!42"}
    result = client.post("/api/v1/auth/register", json=signup)
    assert result.status_code == 201, result.text
    user = result.json()
    assert user["email"] == "new.user@example.com" and user["roles"] == ["Customer"]
    assert "password_hash" not in user and "HttpOnly" in result.headers["set-cookie"]
    with Session(db_engine) as db:
        hashed = db.scalar(select(AppUser.password_hash).where(AppUser.email == user["email"]))
        assert hashed.startswith("$argon2id$") and signup["password"] not in hashed
    assert client.post("/api/v1/auth/register", json={**signup, "email": user["email"].upper()}).status_code == 409
    assert client.post("/api/v1/auth/register", json={**signup, "email": "upgrade@example.com", "roles": ["Organizer"]}).status_code == 422
    assert client.patch("/api/v1/users/me", json={"user_name": "更新後的姓名", "roles": ["Organizer"]}).status_code == 422
    assert client.post("/api/v1/venues", json={"venue_name": "場地", "address": "地址"}).status_code == 403
    assert client.patch(f"/api/v1/users/{user['user_id']}/access", json={"status": "Active", "roles": ["Organizer"]}).status_code == 403


def test_login_profile_password_logout_and_origin(client):
    user = sign_in(client, "customer")
    token = client.cookies[COOKIE_NAME]
    assert client.get("/api/v1/users/me").json() == user
    assert client.patch("/api/v1/users/me", json={"user_name": "更新姓名"}).json()["user_name"] == "更新姓名"
    cross_site = client.patch("/api/v1/users/me", json={"user_name": "錯誤來源"}, headers={"Origin": "http://external.example.net"})
    assert cross_site.status_code == 403 and cross_site.json()["error"]["code"] == "origin_forbidden"
    assert client.post("/api/v1/users/me/password", json={"current_password": "wrong", "new_password": "FreshPassword!42"}).status_code == 422
    updated = client.post("/api/v1/users/me/password", json={"current_password": DEMO_PASSWORD, "new_password": "FreshPassword!42"})
    assert updated.status_code == 204 and client.cookies[COOKIE_NAME] != token
    moved = {"user_name": "更新姓名", "email": "moved@example.com"}
    assert client.patch("/api/v1/users/me", json=moved).status_code == 422
    assert client.patch("/api/v1/users/me", json={**moved, "current_password": "FreshPassword!42", "email": "VENDOR@example.com"}).status_code == 409
    assert client.patch("/api/v1/users/me", json={**moved, "current_password": "FreshPassword!42"}).json()["email"] == moved["email"]
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers={"Cookie": f"{COOKIE_NAME}={token}"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "customer@example.com", "password": "FreshPassword!42"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": moved["email"], "password": "FreshPassword!42"}).status_code == 200


def test_multi_role_permissions_and_deactivation(client, db_engine):
    multi = sign_in(client, "multi")
    assert set(multi["roles"]) == {"Customer", "Vendor", "Staff", "Organizer"}
    assert client.get("/api/v1/venues").status_code == 200
    customer = sign_in(client, "customer")
    token = client.cookies[COOKIE_NAME]
    organizer = sign_in(client, "organizer")
    change = client.patch(f"/api/v1/users/{customer['user_id']}/access", json={"status": "Inactive", "roles": ["Customer", "Vendor"]})
    assert change.status_code == 200 and change.json()["roles"] == ["Customer", "Vendor"]
    assert client.get("/api/v1/users/me", headers={"Cookie": f"{COOKIE_NAME}={token}"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": customer["email"], "password": DEMO_PASSWORD}).status_code == 401
    sign_in(client, "organizer")
    assert client.patch(f"/api/v1/users/{multi['user_id']}/access", json={"status": "Active", "roles": ["Customer"]}).status_code == 200
    result = client.patch(f"/api/v1/users/{organizer['user_id']}/access", json={"status": "Inactive", "roles": ["Organizer"]})
    assert result.status_code == 409 and result.json()["error"]["code"] == "last_organizer"
    reenabled = client.patch(f"/api/v1/users/{customer['user_id']}/access", json={"status": "Active", "roles": ["Customer"]})
    assert reenabled.status_code == 200
    with Session(db_engine) as db:
        assert not db.scalar(select(func.count()).select_from(AuthSession).where(AuthSession.user_id == customer["user_id"]))
    assert sign_in(client, "customer")["roles"] == ["Customer"]


def test_logout_revokes_the_server_session_and_expiry_rejects_stale_sessions(client, db_engine):
    user = sign_in(client, "customer")
    with TestClient(create_app()) as other_browser:
        sign_in(other_browser, "customer")
        with Session(db_engine) as db:
            rows = list(db.scalars(select(AuthSession.token_digest).where(AuthSession.user_id == user["user_id"])))
            assert len(set(rows)) == 2 and all(len(digest) == 64 for digest in rows)
            assert client.cookies[COOKIE_NAME] not in rows and other_browser.cookies[COOKIE_NAME] not in rows
        assert client.post("/api/v1/auth/logout").status_code == 204
        assert client.get("/api/v1/users/me").status_code == 401
        assert other_browser.get("/api/v1/users/me").status_code == 200
        with Session(db_engine) as db, db.begin():
            active = select(func.count()).select_from(AuthSession).where(AuthSession.user_id == user["user_id"])
            assert db.scalar(active) == 1
            db.execute(update(AuthSession).where(AuthSession.user_id == user["user_id"])
                       .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
        assert other_browser.get("/api/v1/users/me").status_code == 401
        sign_in(client, "customer")
        with Session(db_engine) as db:
            assert db.scalar(active) == 1


@pytest.mark.parametrize("account", ["customer", "vendor", "staff"])
def test_organizer_routes_require_the_organizer_role(client, account):
    user = sign_in(client, account)
    assert client.get("/api/v1/users/me").json()["roles"] == user["roles"]
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/venues").status_code == 403
    assert client.get("/api/v1/markets?internal=true").status_code == 403
    assert client.post("/api/v1/venues", json={"venue_name": "權限檢查", "address": "測試資料"}).status_code == 403
