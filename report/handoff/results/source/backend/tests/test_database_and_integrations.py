from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from queue import Queue
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import MarketStatus
from app.core.http import ApiError
from app.db.models import (
    AppUser, Base, Booth, BoothApplication, BoothAssignment, CustomerOrder, Equipment,
    EventEquipment, EventSession, Inventory, MarketEvent, OrderItem, Product, Venue,
    VendorProfile,
)
from app.modules.markets.integrations import MarketIntegrations
from app.modules.markets.service import change_market_status
from app.seed import seed_demo
from test_markets import API, draft, new_market, new_venue


def test_all_tables_and_seed_rerun(db_engine, test_database):
    _, schema = test_database
    assert set(inspect(db_engine).get_table_names(schema)) == {*Base.metadata.tables, "alembic_version"}
    assert len(set(Base.metadata.tables) - {"auth_session"}) == 19
    with Session(db_engine) as db, db.begin():
        before = {table.name: db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables}
        seed_demo(db)
        after = {table.name: db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables}
        assert before == after
        assert before["app_user"] == 5 and before["market_event"] == 6 and before["customer_order"] == 1


def test_postgres_enforces_email_ranges_and_session_trigger(admin, db_engine):
    venue_id = new_venue(admin)["venue_id"]
    data = draft(venue_id)
    market = new_market(admin, data)
    market_id = market["market_id"]
    with Session(db_engine) as db:
        with pytest.raises(IntegrityError, match="uq_app_user_email_lower"), db.begin_nested():
            db.add(AppUser(user_name="重複", email="CUSTOMER@EXAMPLE.COM", password_hash="test-only-value"))
            db.flush()
        original = db.get(MarketEvent, market_id)
        with pytest.raises(IntegrityError, match="ex_market_event_venue_dates"), db.begin_nested():
            db.add(MarketEvent(
                venue_id=venue_id, market_name="同場地衝突", start_date=original.start_date,
                end_date=original.end_date, application_start=original.application_start, application_end=original.application_end,
            ))
            db.flush()
        with pytest.raises(IntegrityError) as bad_session, db.begin_nested():
            db.add(EventSession(
                market_id=market_id, session_date=original.end_date + timedelta(days=1),
                start_time=datetime.strptime("10:00", "%H:%M").time(), end_time=datetime.strptime("12:00", "%H:%M").time(),
            ))
            db.flush()
        assert bad_session.value.orig.diag.constraint_name == "ck_event_session_market_dates"
        assert db.get(Venue, venue_id) is not None


def test_customer_order_timestamp_checks(db_engine):
    with Session(db_engine) as db:
        completed = db.scalar(select(CustomerOrder))
        assert completed.completed_time > completed.order_time and completed.cancelled_time is None
        with pytest.raises(IntegrityError, match="ck_customer_order_state_timestamps"), db.begin_nested():
            completed.status = "Pending"
            db.flush()
        with pytest.raises(IntegrityError, match="ck_customer_order_state_timestamps"), db.begin_nested():
            completed.cancelled_time = completed.order_time
            db.flush()
        with pytest.raises(IntegrityError, match="ck_customer_order_timestamp_order"), db.begin_nested():
            completed.completed_time = completed.order_time - timedelta(seconds=1)
            db.flush()
        with pytest.raises(IntegrityError, match="uq_customer_order_user_id_request_token"), db.begin_nested():
            db.add(CustomerOrder(
                user_id=completed.user_id, assignment_id=completed.assignment_id,
                request_token=completed.request_token, total_amount=Decimal("0"),
            ))
            db.flush()


def add_pending_order(db: Session, market_id: int) -> tuple[int, tuple[int, int]]:
    vendor = db.scalar(select(VendorProfile))
    product = db.scalar(select(Product))
    customer = db.scalar(select(AppUser).where(AppUser.email == "customer@example.com"))
    market = db.get(MarketEvent, market_id)
    booth = Booth(market_id=market_id, booth_no="T01", rental_fee=Decimal("10"))
    application = BoothApplication(
        vendor_id=vendor.vendor_id, market_id=market_id,
        apply_time=market.application_start, status="Approved",
    )
    db.add_all([booth, application])
    db.flush()
    assignment = BoothAssignment(application_id=application.application_id, booth_id=booth.booth_id, assigned_time=market.application_end)
    db.add(assignment)
    db.flush()
    item_key = assignment.assignment_id, product.product_id
    db.add(Inventory(assignment_id=item_key[0], product_id=item_key[1], stocked_qty=3, remaining_qty=1, selling_price=Decimal("50")))
    order = CustomerOrder(
        user_id=customer.user_id, assignment_id=assignment.assignment_id,
        order_time=datetime.now(timezone.utc) - timedelta(minutes=1), request_token=uuid4(), total_amount=Decimal("100"),
    )
    db.add(order)
    db.flush()
    db.add(OrderItem(order_id=order.order_id, product_id=product.product_id, qty=2, unit_price=Decimal("50")))
    return order.order_id, item_key


def test_market_cancellation_is_atomic_with_c_hook(admin, db_engine):
    venue_id = new_venue(admin)["venue_id"]
    market = new_market(admin, draft(venue_id))
    market_id = market["market_id"]
    with Session(db_engine) as db, db.begin():
        order_id, item_key = add_pending_order(db, market_id)
    route = f"{API}/markets/{market_id}/status"
    no_hook = admin.patch(route, json={"status": "Cancelled"})
    assert no_hook.status_code == 409 and no_hook.json()["error"]["code"] == "orders_integration_required"

    def incomplete(db, called_market):
        assert called_market == market_id
        db.get(Inventory, item_key).remaining_qty = 3

    admin.app.state.market_integrations = MarketIntegrations(cancel_pending_orders=incomplete)
    partial = admin.patch(route, json={"status": "Cancelled"})
    assert partial.status_code == 409 and partial.json()["error"]["code"] == "pending_orders_remain"
    with Session(db_engine) as db:
        assert db.get(Inventory, item_key).remaining_qty == 1
        assert db.get(CustomerOrder, order_id).status == "Pending"
        assert db.get(MarketEvent, market_id).status == "Planning"

    calls = []

    def cancel(db, called_market):
        calls.append(called_market)
        db.get(Inventory, item_key).remaining_qty = 3
        order = db.get(CustomerOrder, order_id)
        order.status = "Cancelled"
        order.cancelled_time = datetime.now(timezone.utc)

    admin.app.state.market_integrations = MarketIntegrations(cancel_pending_orders=cancel)
    for _ in range(2):
        assert admin.patch(route, json={"status": "Cancelled"}).status_code == 200
    assert calls == [market_id]
    with Session(db_engine) as db:
        order = db.get(CustomerOrder, order_id)
        assert order.status == "Cancelled" and order.cancelled_time >= order.order_time and order.completed_time is None
        assert db.get(Inventory, item_key).remaining_qty == 3
        assert db.get(MarketEvent, market_id).status == "Cancelled"


def test_market_date_change_requires_d_resource_check(admin, db_engine):
    venue_id = new_venue(admin)["venue_id"]
    market_id = new_market(admin, draft(venue_id))["market_id"]
    with Session(db_engine) as db, db.begin():
        equipment = Equipment(equipment_name="帳篷", total_qty=3)
        db.add(equipment)
        db.flush()
        equipment_id = equipment.equipment_id
        db.add(EventEquipment(market_id=market_id, equipment_id=equipment_id, qty=2))
    route = f"{API}/markets/{market_id}"
    proposed = draft(venue_id, end_date="2100-02-12")
    blocked = admin.put(route, json=proposed)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "equipment_integration_required"

    def reject(db, current, start, end):
        assert current.market_id == market_id and current.end_date.isoformat() == "2100-02-11"
        assert end.isoformat() == proposed["end_date"]
        db.get(EventEquipment, (market_id, equipment_id)).qty = 1
        raise ApiError(409, "equipment_conflict", "測試用器材衝突")

    admin.app.state.market_integrations = MarketIntegrations(validate_equipment_dates=reject)
    rejection = admin.put(route, json=proposed)
    assert rejection.status_code == 409 and rejection.json()["error"]["code"] == "equipment_conflict"
    with Session(db_engine) as db:
        assert db.get(EventEquipment, (market_id, equipment_id)).qty == 2
        assert db.get(MarketEvent, market_id).end_date.isoformat() == "2100-02-11"

    def wrongly_commits(db, market, start, end):
        db.get(EventEquipment, (market.market_id, equipment_id)).qty = 1
        db.commit()

    admin.app.state.market_integrations = MarketIntegrations(validate_equipment_dates=wrongly_commits)
    rejection = admin.put(route, json=proposed)
    assert rejection.status_code == 409 and rejection.json()["error"]["code"] == "integration_transaction_boundary"
    with Session(db_engine) as db:
        assert db.get(EventEquipment, (market_id, equipment_id)).qty == 2
        assert db.get(MarketEvent, market_id).end_date.isoformat() == "2100-02-11"


@pytest.mark.parametrize("failure", ["not_cancelled", "stock_missing", "commits"])
def test_cancellation_rejects_wrong_status_stock_or_transaction(admin, db_engine, failure):
    market_id = new_market(admin, draft(new_venue(admin)["venue_id"]))["market_id"]
    with Session(db_engine) as db, db.begin():
        order_id, item_key = add_pending_order(db, market_id)

    def invalid_cancellation(db, cancelled_market):
        assert cancelled_market == market_id
        order = db.get(CustomerOrder, order_id)
        if failure == "not_cancelled":
            order.status = "Completed"
            order.completed_time = datetime.now(timezone.utc)
        else:
            order.status = "Cancelled"
            order.cancelled_time = datetime.now(timezone.utc)
        if failure != "stock_missing":
            db.get(Inventory, item_key).remaining_qty = 3
        if failure == "commits":
            db.commit()

    expected = {
        "not_cancelled": "pending_orders_remain",
        "stock_missing": "inventory_restore_incomplete",
        "commits": "integration_transaction_boundary",
    }
    admin.app.state.market_integrations = MarketIntegrations(cancel_pending_orders=invalid_cancellation)
    response = admin.patch(f"{API}/markets/{market_id}/status", json={"status": "Cancelled"})
    assert response.status_code == 409 and response.json()["error"]["code"] == expected[failure]
    with Session(db_engine) as db:
        order = db.get(CustomerOrder, order_id)
        assert order.status == "Pending" and order.completed_time is None and order.cancelled_time is None
        assert db.get(Inventory, item_key).remaining_qty == 1
        assert db.get(MarketEvent, market_id).status == "Planning"


def test_market_cancellation_waits_for_concurrent_order_transaction(admin, db_engine):
    market_id = new_market(admin, draft(new_venue(admin)["venue_id"]))["market_id"]
    waiting_pid = Queue()

    def cancel_market():
        with Session(db_engine) as cancellation:
            waiting_pid.put(cancellation.scalar(select(func.pg_backend_pid())))
            with pytest.raises(ApiError) as rejected:
                change_market_status(cancellation, market_id, MarketStatus.CANCELLED, MarketIntegrations())
            return rejected.value.code

    with Session(db_engine) as checkout, ThreadPoolExecutor(max_workers=1) as pool:
        checkout.execute(select(MarketEvent).where(MarketEvent.market_id == market_id).with_for_update(read=True))
        checkout_pid = checkout.scalar(select(func.pg_backend_pid()))
        future = pool.submit(cancel_market)
        try:
            cancel_pid = waiting_pid.get(timeout=5)
            assert cancel_pid != checkout_pid
            with db_engine.connect() as observer:
                deadline = monotonic() + 5
                while checkout_pid not in observer.execute(
                    text("SELECT pg_blocking_pids(:pid)"), {"pid": cancel_pid}
                ).scalar_one():
                    assert monotonic() < deadline, "cancellation did not wait for the checkout lock"
                    sleep(0.02)
            order_id, _ = add_pending_order(checkout, market_id)
            checkout.commit()
            assert future.result(timeout=5) == "orders_integration_required"
        finally:
            # Release the lock before the executor joins if an assertion fails.
            checkout.rollback()
    with Session(db_engine) as db:
        assert db.get(MarketEvent, market_id).status == "Planning"
        assert db.get(CustomerOrder, order_id).status == "Pending"
