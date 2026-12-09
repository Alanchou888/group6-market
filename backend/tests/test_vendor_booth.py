"""B 模組：攤商、商品、攤位、申請與分配的 PostgreSQL 整合測試。"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.http import ApiError
from app.db.models import (
    AppUser, BoothApplication, BoothAssignment, CustomerOrder, Inventory, OrderItem, Product, VendorProfile,
)
from app.main import create_app
from app.modules.vendor_booth import service
from app.modules.vendor_booth.integrations import VendorBoothIntegrations
from app.seed import DEMO_PASSWORD
from test_markets import API, draft, new_market, new_venue


@pytest.fixture
def login(db_engine):
    """每個角色使用獨立的 TestClient，避免共用 Cookie。"""
    with ExitStack() as stack:
        def make(email: str, integrations: VendorBoothIntegrations | None = None) -> TestClient:
            client = stack.enter_context(TestClient(create_app(vendor_booth_integrations=integrations)))
            response = client.post(f"{API}/auth/login", json={"email": email, "password": DEMO_PASSWORD})
            assert response.status_code == 200, response.text
            return client
        yield make


def applying_market(admin, name="攤位測試市集", *, open_window=True):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=1) if open_window else now + timedelta(days=1)
    venue_id = new_venue(admin, f"{name}場地")["venue_id"]
    market = new_market(admin, draft(
        venue_id, name, application_start=start.isoformat(), application_end="2100-02-09T17:00:00+08:00",
    ))
    assert admin.patch(f"{API}/markets/{market['market_id']}/status", json={"status": "Applying"}).status_code == 200
    return market["market_id"]


def vendor_user(admin, client_factory, name: str):
    """註冊一般會員，由 Organizer 授予 Vendor 角色並建立品牌。"""
    email = f"{name}-{uuid4().hex[:6]}@example.com"
    signup = TestClient(admin.app)
    assert signup.post(f"{API}/auth/register", json={"user_name": name, "email": email, "password": DEMO_PASSWORD}).status_code == 201
    user_id = admin.get(f"{API}/users", params={"q": email}).json()["items"][0]["user_id"]
    granted = admin.patch(f"{API}/users/{user_id}/access", json={"status": "Active", "roles": ["Customer", "Vendor"]})
    assert granted.status_code == 200, granted.text
    client = client_factory(email)
    created = client.post(f"{API}/vendors", json={"brand_name": name, "phone": "0911-222333", "description": "測試品牌"})
    assert created.status_code == 201, created.text
    return client, created.json()


def error_code(response):
    return response.json()["error"]["code"]


def test_vendor_profile_one_per_account_and_public_view(admin, login):
    vendor = login("vendor@example.com")
    mine = vendor.get(f"{API}/vendors/me")
    assert mine.status_code == 200 and mine.json()["brand_name"] == "拾葉小農"
    duplicate = vendor.post(f"{API}/vendors", json={"brand_name": "第二品牌", "phone": "0900"})
    assert duplicate.status_code == 409 and error_code(duplicate) == "vendor_profile_exists"
    updated = vendor.put(f"{API}/vendors/me", json={"brand_name": "拾葉小農園", "phone": "02-2345 6789", "description": "當季蔬果"})
    assert updated.status_code == 200 and updated.json()["brand_name"] == "拾葉小農園"
    vendor_id = updated.json()["vendor_id"]

    guest = TestClient(admin.app)
    public = guest.get(f"{API}/vendors/{vendor_id}")
    assert public.status_code == 200 and "phone" not in public.json()
    assert guest.get(f"{API}/vendors", params={"q": "小農園"}).json()["total"] == 1
    assert guest.get(f"{API}/vendors/me").status_code == 401
    customer = login("customer@example.com")
    assert customer.post(f"{API}/vendors", json={"brand_name": "偷建", "phone": "0900"}).status_code == 403
    blank = vendor.put(f"{API}/vendors/me", json={"brand_name": "   ", "phone": "0900"})
    assert blank.status_code == 422

    with Session(admin.app.state.session_factory.kw["bind"]) as db, pytest.raises(IntegrityError):
        db.add(VendorProfile(user_id=mine.json()["user_id"], brand_name="重複", phone="0900"))
        db.commit()


def test_categories_and_products_ownership(admin, login):
    vendor = login("vendor@example.com")
    other, _ = vendor_user(admin, login, "另一攤商")
    guest = TestClient(admin.app)

    assert vendor.post(f"{API}/products/categories", json={"category_name": "手作"}).status_code == 403
    category = admin.post(f"{API}/products/categories", json={"category_name": " 手作 "})
    assert category.status_code == 201 and category.json()["category_name"] == "手作"
    category_id = category.json()["category_id"]
    for name in ("手作", "農產"):
        taken = admin.post(f"{API}/products/categories", json={"category_name": name})
        assert taken.status_code == 409 and error_code(taken) == "category_name_taken"
    assert admin.put(f"{API}/products/categories/{category_id}", json={"category_name": "手作工藝"}).status_code == 200
    assert guest.get(f"{API}/products/categories").json()["total"] == 2

    created = vendor.post(f"{API}/products", json={
        "category_id": category_id, "product_name": "陶杯", "base_price": "320.50", "description": "手拉坯",
    })
    assert created.status_code == 201, created.text
    product = created.json()
    assert product["base_price"] == "320.50" and product["category_name"] == "手作工藝"
    url = f"{API}/products/{product['product_id']}"

    # 跨帳號修改、停用皆拒絕。
    assert other.put(url, json={"category_id": category_id, "product_name": "偷改", "base_price": 1}).status_code == 403
    assert other.patch(f"{url}/status", json={"status": "Inactive"}).status_code == 403
    assert vendor.post(f"{API}/products", json={"category_id": 999999, "product_name": "x", "base_price": 1}).status_code == 422
    assert vendor.post(f"{API}/products", json={"category_id": category_id, "product_name": "x", "base_price": -1}).status_code == 422

    assert guest.get(f"{API}/products", params={"category_id": category_id}).json()["total"] == 1
    assert vendor.patch(f"{url}/status", json={"status": "Inactive"}).json()["status"] == "Inactive"
    # 公開列表只顯示啟用商品；擁有者仍可看歷史狀態。
    assert guest.get(f"{API}/products", params={"category_id": category_id}).json()["total"] == 0
    assert guest.get(url).status_code == 404 and other.get(url).status_code == 404
    assert vendor.get(url).json()["status"] == "Inactive"
    history = vendor.get(f"{API}/products", params={"mine": True, "status": "Inactive"}).json()
    assert [item["product_id"] for item in history["items"]] == [product["product_id"]]
    assert other.get(f"{API}/products", params={"mine": True}).json()["total"] == 0


def test_booths_unique_per_market_and_market_state(admin, login):
    market_id = applying_market(admin)
    vendor = login("vendor@example.com")
    payload = {"market_id": market_id, "booth_no": "A01", "area": "入口", "rental_fee": "500"}
    assert vendor.post(f"{API}/booths", json=payload).status_code == 403
    booth = admin.post(f"{API}/booths", json=payload)
    assert booth.status_code == 201 and booth.json()["status"] == "Open"
    duplicate = admin.post(f"{API}/booths", json=payload)
    assert duplicate.status_code == 409 and error_code(duplicate) == "booth_no_taken"
    second = admin.post(f"{API}/booths", json={**payload, "booth_no": "A02"}).json()
    renamed = admin.put(f"{API}/booths/{second['booth_id']}", json={"booth_no": "A01", "rental_fee": 1})
    assert renamed.status_code == 409 and error_code(renamed) == "booth_no_taken"
    edited = admin.put(f"{API}/booths/{second['booth_id']}", json={"booth_no": "B01", "area": "後排", "rental_fee": "350.25"})
    assert edited.json()["rental_fee"] == "350.25"
    listed = admin.get(f"{API}/booths", params={"market_id": market_id, "q": "B0"}).json()
    assert listed["total"] == 1 and listed["items"][0]["booth_no"] == "B01"
    # 已結束的市集不能再新增攤位。
    finished = admin.get(f"{API}/markets", params={"status": "Finished"}).json()["items"][0]["market_id"]
    late = admin.post(f"{API}/booths", json={**payload, "market_id": finished, "booth_no": "Z99"})
    assert late.status_code == 409 and error_code(late) == "market_status_conflict"


def test_application_window_revision_and_withdrawal(admin, login):
    market_id = applying_market(admin)
    closed_market = applying_market(admin, "尚未開放市集", open_window=False)
    vendor = login("vendor@example.com")
    other, _ = vendor_user(admin, login, "旁觀攤商")

    early = vendor.post(f"{API}/applications", json={"market_id": closed_market})
    assert early.status_code == 409 and error_code(early) == "application_closed"
    application = vendor.post(f"{API}/applications", json={"market_id": market_id, "application_note": "需要電源"})
    assert application.status_code == 201, application.text
    data = application.json()
    assert data["status"] == "Pending" and data["market_name"] == "攤位測試市集"
    duplicate = vendor.post(f"{API}/applications", json={"market_id": market_id})
    assert duplicate.status_code == 409 and error_code(duplicate) == "application_exists"

    url = f"{API}/applications/{data['application_id']}"
    assert other.patch(url, json={"application_note": "偷改"}).status_code == 403
    assert other.post(f"{url}/withdraw").status_code == 403
    assert other.get(f"{API}/applications").json()["total"] == 0
    assert vendor.patch(url, json={"application_note": "需要電源與桌子"}).json()["application_note"] == "需要電源與桌子"

    # 候補中仍可修改；通過後不能自行修改或撤回。
    assert admin.patch(f"{url}/review", json={"status": "Waitlisted"}).json()["status"] == "Waitlisted"
    assert vendor.patch(url, json={"application_note": "候補也可修改"}).status_code == 200
    assert admin.patch(f"{url}/review", json={"status": "Approved"}).json()["status"] == "Approved"
    locked = vendor.patch(url, json={"application_note": "通過後修改"})
    assert locked.status_code == 409 and error_code(locked) == "application_locked"
    assert vendor.post(f"{url}/withdraw").status_code == 409
    invalid = admin.patch(f"{url}/review", json={"status": "Pending"})
    assert invalid.status_code == 409 and error_code(invalid) == "invalid_application_transition"

    # 另一個品牌撤回後，在申請期間內可重新送出並沿用原申請代號。
    mine = other.post(f"{API}/applications", json={"market_id": market_id}).json()
    withdrawn = other.post(f"{API}/applications/{mine['application_id']}/withdraw")
    assert withdrawn.json()["status"] == "Cancelled"
    again = other.post(f"{API}/applications", json={"market_id": market_id, "application_note": "重新申請"})
    assert again.status_code == 201 and again.json()["application_id"] == mine["application_id"]
    assert again.json()["status"] == "Pending"

    review = admin.get(f"{API}/applications", params={"market_id": market_id}).json()
    assert review["total"] == 2
    assert vendor.get(f"{API}/applications", params={"mine": True}).json()["total"] >= 1

    # 截止後不能送出：把申請截止改到過去。
    admin.patch(f"{API}/markets/{market_id}/status", json={"status": "Ready"})
    late = login("multi@example.com")
    if late.get(f"{API}/vendors/me").status_code == 404:
        late.post(f"{API}/vendors", json={"brand_name": "多角色品牌", "phone": "0900"})
    after = late.post(f"{API}/applications", json={"market_id": market_id})
    assert after.status_code == 409 and error_code(after) == "application_closed"

    with Session(admin.app.state.session_factory.kw["bind"]) as db, pytest.raises(IntegrityError):
        row = db.get(BoothApplication, data["application_id"])
        db.add(BoothApplication(vendor_id=row.vendor_id, market_id=row.market_id))
        db.commit()


def setup_assignment_scene(admin, login, booths=("A01", "A02")):
    market_id = applying_market(admin)
    vendor = login("vendor@example.com")
    other, _ = vendor_user(admin, login, "競爭攤商")
    booth_ids = [
        admin.post(f"{API}/booths", json={"market_id": market_id, "booth_no": no, "rental_fee": "300"}).json()["booth_id"]
        for no in booths
    ]
    applications = []
    for client in (vendor, other):
        app = client.post(f"{API}/applications", json={"market_id": market_id}).json()
        admin.patch(f"{API}/applications/{app['application_id']}/review", json={"status": "Approved"})
        applications.append(app["application_id"])
    return market_id, vendor, other, booth_ids, applications


def test_assignment_cancel_reassign_close_and_exit(admin, login):
    market_id, vendor, other, (booth_a, booth_b), (app_vendor, app_other) = setup_assignment_scene(admin, login)

    pending = vendor.post(f"{API}/applications", json={"market_id": applying_market(admin, "另一場")}).json()
    mismatch = admin.post(f"{API}/assignments", json={"application_id": pending["application_id"], "booth_id": booth_a})
    assert mismatch.status_code == 409 and error_code(mismatch) == "market_mismatch"

    first = admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_a})
    assert first.status_code == 201, first.text
    first = first.json()
    assert first["booth_no"] == "A01" and first["brand_name"] == "拾葉小農"
    taken = admin.post(f"{API}/assignments", json={"application_id": app_other, "booth_id": booth_a})
    assert taken.status_code == 409 and error_code(taken) == "booth_already_assigned"
    twice = admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_b})
    assert twice.status_code == 409 and error_code(twice) == "application_already_assigned"

    # Vendor 只能讀自己的分配。
    assert vendor.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_b}).status_code == 403
    assert [item["assignment_id"] for item in vendor.get(f"{API}/assignments", params={"market_id": market_id}).json()["items"]] == [first["assignment_id"]]
    assert other.get(f"{API}/assignments").json()["total"] == 0

    # 有 Active 分配時不能關閉攤位。
    blocked = admin.patch(f"{API}/booths/{booth_a}/status", json={"status": "Closed"})
    assert blocked.status_code == 409 and error_code(blocked) == "booth_has_assignment"
    assert admin.get(f"{API}/booths", params={"market_id": market_id}).json()["items"][0]["assigned_brand_name"] == "拾葉小農"

    # 取消後重新分配，舊紀錄保留。
    cancelled = admin.post(f"{API}/assignments/{first['assignment_id']}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "Cancelled"
    assert admin.post(f"{API}/assignments/{first['assignment_id']}/cancel").status_code == 409
    moved = admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_b})
    assert moved.status_code == 201 and moved.json()["assignment_id"] != first["assignment_id"]
    assert admin.post(f"{API}/assignments", json={"application_id": app_other, "booth_id": booth_a}).status_code == 201
    guest = TestClient(admin.app)
    exhibitors = guest.get(f"{API}/vendors", params={"market_id": market_id}).json()["items"]
    assert sorted(item["brand_name"] for item in exhibitors) == ["拾葉小農", "競爭攤商"]
    history = admin.get(f"{API}/assignments", params={"market_id": market_id}).json()
    assert history["total"] == 3 and sorted(item["status"] for item in history["items"]) == ["Active", "Active", "Cancelled"]

    closed = admin.patch(f"{API}/booths/{booth_a}/status", json={"status": "Closed"})
    assert closed.status_code == 409
    # 通過後的退出由 Organizer 處理，會一起取消分配。
    exit_ = admin.patch(f"{API}/applications/{app_other}/review", json={"status": "Cancelled"})
    assert exit_.status_code == 200 and exit_.json()["status"] == "Cancelled" and exit_.json()["active_assignment_id"] is None
    assert admin.patch(f"{API}/booths/{booth_a}/status", json={"status": "Closed"}).json()["status"] == "Closed"
    closed_assign = admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_a})
    assert closed_assign.status_code == 409

    # 未通過的申請不能分配。
    waiting = vendor_user(admin, login, "候補攤商")[0].post(f"{API}/applications", json={"market_id": market_id}).json()
    assert admin.post(f"{API}/assignments", json={"application_id": waiting["application_id"], "booth_id": booth_b}).status_code == 409


def run_concurrently(db_engine, jobs):
    barrier = Barrier(len(jobs))

    def run(job):
        with Session(db_engine) as db:
            barrier.wait()
            try:
                job(db)
                return 201
            except ApiError as error:
                db.rollback()
                return error.status

    with ThreadPoolExecutor(len(jobs)) as pool:
        return sorted(pool.map(run, jobs))


def active_rows(db_engine, column, value):
    with db_engine.connect() as connection:
        return connection.execute(
            text(f"SELECT count(*) FROM booth_assignment WHERE {column} = :value AND status = 'Active'"), {"value": value},
        ).scalar_one()


def test_concurrent_assignment_of_same_booth(admin, login, db_engine):
    _, _, _, (booth_a, _), (app_vendor, app_other) = setup_assignment_scene(admin, login)
    results = run_concurrently(db_engine, [
        lambda db: service.create_assignment(db, app_vendor, booth_a),
        lambda db: service.create_assignment(db, app_other, booth_a),
    ])
    assert results == [201, 409]
    assert active_rows(db_engine, "booth_id", booth_a) == 1


def test_concurrent_assignment_of_same_application(admin, login, db_engine):
    _, _, _, (booth_a, booth_b), (app_vendor, _) = setup_assignment_scene(admin, login)
    results = run_concurrently(db_engine, [
        lambda db: service.create_assignment(db, app_vendor, booth_a),
        lambda db: service.create_assignment(db, app_vendor, booth_b),
    ])
    assert results == [201, 409]
    assert active_rows(db_engine, "application_id", app_vendor) == 1


def test_partial_unique_index_is_last_line_of_defence(admin, login, db_engine, monkeypatch):
    _, _, _, (booth_a, _), (app_vendor, app_other) = setup_assignment_scene(admin, login)
    assert admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_a}).status_code == 201
    # 模擬應用層檢查遺漏，資料庫索引仍回 409 並回滾。
    monkeypatch.setattr(service, "_active_assignments", lambda *args, **kwargs: [])
    raced = admin.post(f"{API}/assignments", json={"application_id": app_other, "booth_id": booth_a})
    assert raced.status_code == 409 and error_code(raced) == "booth_already_assigned"
    assert active_rows(db_engine, "booth_id", booth_a) == 1
    with db_engine.connect() as connection, pytest.raises(IntegrityError):
        connection.execute(text(
            "INSERT INTO booth_assignment (application_id, booth_id) VALUES (:a, :b)"
        ), {"a": app_vendor, "b": booth_a})


def add_pending_order(db_engine, assignment_id: int) -> tuple[int, int]:
    with Session(db_engine) as db, db.begin():
        product = db.scalar(select(Product))
        customer = db.scalar(select(AppUser).where(AppUser.email == "customer@example.com"))
        db.add(Inventory(assignment_id=assignment_id, product_id=product.product_id, stocked_qty=5, remaining_qty=2, selling_price=Decimal("75")))
        order = CustomerOrder(
            user_id=customer.user_id, assignment_id=assignment_id, request_token=uuid4(), total_amount=Decimal("150"),
            order_time=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        db.add(order)
        db.flush()
        db.add(OrderItem(order_id=order.order_id, product_id=product.product_id, qty=2, unit_price=Decimal("75")))
        return order.order_id, product.product_id


def test_cancel_with_pending_orders_requires_c_and_is_atomic(admin, login, db_engine):
    _, _, _, (booth_a, _), (app_vendor, _) = setup_assignment_scene(admin, login)
    assignment_id = admin.post(f"{API}/assignments", json={"application_id": app_vendor, "booth_id": booth_a}).json()["assignment_id"]
    order_id, product_id = add_pending_order(db_engine, assignment_id)
    route = f"{API}/assignments/{assignment_id}/cancel"

    blocked = admin.post(route)
    assert blocked.status_code == 409 and error_code(blocked) == "orders_integration_required"
    exit_blocked = admin.patch(f"{API}/applications/{app_vendor}/review", json={"status": "Cancelled"})
    assert exit_blocked.status_code == 409

    def broken(db, called):
        assert called == assignment_id
        order = db.get(CustomerOrder, order_id)
        order.status, order.cancelled_time = "Cancelled", func.now()
        # 漏掉庫存回補 → B 對帳失敗，整筆回滾。

    broken_client = login("organizer@example.com", VendorBoothIntegrations(cancel_pending_assignment_orders=broken))
    partial = broken_client.post(route)
    assert partial.status_code == 409 and error_code(partial) == "inventory_restore_incomplete"
    with Session(db_engine) as db:
        assert db.get(CustomerOrder, order_id).status == "Pending"
        assert db.get(BoothAssignment, assignment_id).status == "Active"
        assert db.get(Inventory, (assignment_id, product_id)).remaining_qty == 2

    def committing(db, called):
        db.commit()

    sneaky = login("organizer@example.com", VendorBoothIntegrations(cancel_pending_assignment_orders=committing))
    boundary = sneaky.post(route)
    assert boundary.status_code == 409 and error_code(boundary) == "integration_transaction_boundary"

    def complete(db, called):
        order = db.get(CustomerOrder, order_id)
        order.status, order.cancelled_time = "Cancelled", func.now()
        for item in db.scalars(select(OrderItem).where(OrderItem.order_id == order_id)):
            db.get(Inventory, (called, item.product_id), with_for_update=True).remaining_qty += item.qty

    integrated = login("organizer@example.com", VendorBoothIntegrations(cancel_pending_assignment_orders=complete))
    done = integrated.post(route)
    assert done.status_code == 200 and done.json()["status"] == "Cancelled"
    with Session(db_engine) as db:
        order = db.get(CustomerOrder, order_id)
        assert order.status == "Cancelled" and order.cancelled_time is not None
        assert db.get(Inventory, (assignment_id, product_id)).remaining_qty == 4
    # 庫存只回補一次。
    assert integrated.post(route).status_code == 409
    with Session(db_engine) as db:
        assert db.get(Inventory, (assignment_id, product_id)).remaining_qty == 4


def test_review_requires_market_state_and_roles(admin, login):
    market_id = applying_market(admin)
    vendor = login("vendor@example.com")
    application = vendor.post(f"{API}/applications", json={"market_id": market_id}).json()
    url = f"{API}/applications/{application['application_id']}/review"
    assert vendor.patch(url, json={"status": "Approved"}).status_code == 403
    assert TestClient(admin.app).get(f"{API}/applications").status_code == 401
    customer = login("customer@example.com")
    assert customer.get(f"{API}/applications").status_code == 403
    for status in ("Ready", "Ongoing"):
        admin.patch(f"{API}/markets/{market_id}/status", json={"status": status})
    late = admin.patch(url, json={"status": "Approved"})
    assert late.status_code == 409 and error_code(late) == "market_status_conflict"
