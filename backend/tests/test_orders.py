"""Module C: inventory, orders, pickup, cancellation and the A/B integration callbacks.

All tests run against the PostgreSQL named by TEST_DATABASE_URL. The service clock is pinned to
fixed instants in the year 2100 so that business-hour boundaries are reproducible.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from queue import Queue
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import TAIPEI
from app.core.http import ApiError
from app.db.models import (
    AppUser,
    Booth,
    BoothApplication,
    BoothAssignment,
    CustomerOrder,
    EventSession,
    Inventory,
    MarketEvent,
    OrderItem,
    Product,
    ProductCategory,
    VendorProfile,
    Venue,
)
from app.main import create_app
from app.modules.markets.integrations import MarketIntegrations
from app.modules.orders import service
from app.modules.orders.schemas import OrderDraft, OrderScope
from app.seed import DEMO_PASSWORD

API = "/api/v1"
MARKET_DAY = date(2100, 2, 10)
OPEN = datetime(2100, 2, 10, 10, 30, tzinfo=TAIPEI)


class Clock:
    def __init__(self, now: datetime):
        self.now = now

    def __call__(self, db) -> datetime:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    pinned = Clock(OPEN)
    monkeypatch.setattr(service, "current_time", pinned)
    return pinned


@pytest.fixture
def connect(db_engine):
    with ExitStack() as stack:

        def open_client(
            email: str | None = None,
            integrations: MarketIntegrations | None = None,
            password: str = DEMO_PASSWORD,
        ) -> TestClient:
            client = stack.enter_context(TestClient(create_app(integrations)))
            if email:
                signed = client.post(
                    f"{API}/auth/login", json={"email": email, "password": password}
                )
                assert signed.status_code == 200, signed.text
            return client

        yield open_client


@dataclass
class World:
    market_id: int
    booth_id: int
    assignment_id: int
    other_assignment_id: int
    vendor_id: int
    other_vendor_id: int
    category_id: int
    guava: int
    jam: int
    off_sale: int
    retired: int
    unstocked: int
    foreign: int


def user_id(db: Session, email: str) -> int:
    return db.scalar(select(AppUser.user_id).where(AppUser.email == email))


def build_world(
    engine,
    name: str = "訂單測試市集",
    status: str = "Ongoing",
    start: date = MARKET_DAY,
) -> World:
    with Session(engine) as db, db.begin():
        venue = Venue(venue_name=f"{name}場地", address="臺北市測試路 9 號")
        db.add(venue)
        db.flush()
        market = MarketEvent(
            venue_id=venue.venue_id,
            market_name=name,
            start_date=start,
            end_date=start + timedelta(days=1),
            application_start=datetime.combine(
                start - timedelta(days=30), time(9), TAIPEI
            ),
            application_end=datetime.combine(
                start - timedelta(days=1), time(18), TAIPEI
            ),
            status=status,
        )
        db.add(market)
        db.flush()
        for offset in (0, 1):
            db.add(
                EventSession(
                    market_id=market.market_id,
                    session_date=start + timedelta(days=offset),
                    start_time=time(10),
                    end_time=time(17),
                )
            )
        vendor = db.scalar(
            select(VendorProfile).where(
                VendorProfile.user_id == user_id(db, "vendor@example.com")
            )
        )
        multi = user_id(db, "multi@example.com")
        other = db.scalar(select(VendorProfile).where(VendorProfile.user_id == multi))
        if other is None:
            other = VendorProfile(
                user_id=multi, brand_name="山邊果醬", phone="0900222333"
            )
            db.add(other)
        category = ProductCategory(category_name=f"{name}分類")
        db.add(category)
        db.flush()

        def product(
            owner: VendorProfile, label: str, status: str = "Active"
        ) -> Product:
            item = Product(
                vendor_id=owner.vendor_id,
                category_id=category.category_id,
                product_name=f"{label}",
                base_price=Decimal("10.00"),
                status=status,
            )
            db.add(item)
            return item

        guava, jam = product(vendor, f"{name}芭樂"), product(vendor, f"{name}桑葚醬")
        off_sale, retired = (
            product(vendor, f"{name}停售品"),
            product(vendor, f"{name}下架品", "Inactive"),
        )
        unstocked, foreign = (
            product(vendor, f"{name}新品"),
            product(other, f"{name}外攤商品"),
        )
        assignments = []
        for owner, booth_no in ((vendor, "C01"), (other, "C02")):
            booth = Booth(
                market_id=market.market_id, booth_no=booth_no, rental_fee=Decimal("100")
            )
            application = BoothApplication(
                vendor_id=owner.vendor_id, market_id=market.market_id, status="Approved"
            )
            db.add_all([booth, application])
            db.flush()
            assignment = BoothAssignment(
                application_id=application.application_id, booth_id=booth.booth_id
            )
            db.add(assignment)
            db.flush()
            assignments.append((assignment, booth))
        (mine, booth), (theirs, _) = assignments
        for assignment, item, stocked, price, sale in (
            (mine, guava, 5, "80.00", "OnSale"),
            (mine, jam, 3, "35.50", "OnSale"),
            (mine, off_sale, 2, "10.00", "OffSale"),
            (mine, retired, 2, "10.00", "OnSale"),
            (theirs, foreign, 4, "120.00", "OnSale"),
        ):
            db.add(
                Inventory(
                    assignment_id=assignment.assignment_id,
                    product_id=item.product_id,
                    stocked_qty=stocked,
                    remaining_qty=stocked,
                    selling_price=Decimal(price),
                    status=sale,
                )
            )
        db.flush()
        return World(
            market.market_id,
            booth.booth_id,
            mine.assignment_id,
            theirs.assignment_id,
            vendor.vendor_id,
            other.vendor_id,
            category.category_id,
            guava.product_id,
            jam.product_id,
            off_sale.product_id,
            retired.product_id,
            unstocked.product_id,
            foreign.product_id,
        )


@pytest.fixture
def world(db_engine) -> World:
    return build_world(db_engine)


def order(client: TestClient, assignment_id: int, *lines: tuple[int, int], token=None):
    return client.post(
        f"{API}/orders",
        json={
            "assignment_id": assignment_id,
            "request_token": str(token or uuid4()),
            "items": [
                {"product_id": product_id, "qty": qty} for product_id, qty in lines
            ],
        },
    )


def remaining(engine, assignment_id: int, product_id: int) -> int:
    with Session(engine) as db:
        return db.get(Inventory, (assignment_id, product_id)).remaining_qty


def assert_stock_invariant(engine) -> None:
    """remaining_qty = stocked_qty - Pending and Completed quantities of the same inventory row."""
    with engine.connect() as connection:
        drift = connection.execute(
            text("""
            SELECT i.assignment_id, i.product_id, i.stocked_qty, i.remaining_qty, COALESCE(SUM(oi.qty), 0) AS used
            FROM inventory i
            LEFT JOIN customer_order o ON o.assignment_id = i.assignment_id AND o.status IN ('Pending', 'Completed')
            LEFT JOIN order_item oi ON oi.order_id = o.order_id AND oi.product_id = i.product_id
            GROUP BY i.assignment_id, i.product_id
            HAVING i.remaining_qty <> i.stocked_qty - COALESCE(SUM(oi.qty), 0)
        """)
        ).all()
    assert drift == []


# --- Public catalogue ------------------------------------------------------------------------


def test_public_inventory_shows_only_visible_items_with_filters(
    connect, world, clock, db_engine
):
    visitor = connect()
    listed = visitor.get(f"{API}/inventory", params={"market_id": world.market_id})
    assert listed.status_code == 200
    body = listed.json()
    assert {item["product_id"] for item in body["items"]} == {
        world.guava,
        world.jam,
        world.foreign,
    }
    assert body["total"] == 3 and body["page_size"] == 12
    guava = next(item for item in body["items"] if item["product_id"] == world.guava)
    assert (
        guava["selling_price"] == "80.00"
        and guava["remaining_qty"] == 5
        and guava["order_window"] == "open"
    )
    assert (
        "stocked_qty" not in guava
        and guava["brand_name"] == "拾葉小農"
        and guava["booth_no"] == "C01"
    )

    def ids(**params):
        response = visitor.get(
            f"{API}/inventory", params={"market_id": world.market_id, **params}
        )
        assert response.status_code == 200, response.text
        return {item["product_id"] for item in response.json()["items"]}

    assert ids(vendor_id=world.other_vendor_id) == {world.foreign}
    assert ids(category_id=world.category_id) == {world.guava, world.jam, world.foreign}
    assert ids(min_price="40", max_price="100") == {world.guava}
    assert ids(q="桑葚") == {world.jam}
    assert ids(q="山邊") == {world.foreign}
    assert ids(page=2, page_size=2) and len(ids(page_size=2)) == 2
    bad = visitor.get(f"{API}/inventory", params={"min_price": "9", "max_price": "1"})
    assert (
        bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_price_range"
    )
    assert (
        visitor.get(f"{API}/inventory", params={"min_price": "-1"}).status_code == 422
    )

    facets = visitor.get(
        f"{API}/inventory/facets", params={"market_id": world.market_id}
    ).json()
    assert facets["order_window"] == "open"
    assert [brand["brand_name"] for brand in facets["brands"]] == sorted(
        ["拾葉小農", "山邊果醬"]
    )

    clock.now = datetime(2100, 2, 10, 8, 0, tzinfo=TAIPEI)
    assert (
        visitor.get(
            f"{API}/inventory/facets", params={"market_id": world.market_id}
        ).json()["order_window"]
        == "upcoming"
    )
    clock.now = datetime(2100, 2, 11, 17, 0, tzinfo=TAIPEI)
    assert (
        visitor.get(
            f"{API}/inventory/facets", params={"market_id": world.market_id}
        ).json()["order_window"]
        == "closed"
    )

    with Session(db_engine) as db, db.begin():
        db.get(MarketEvent, world.market_id).status = "Planning"
    assert ids() == set()
    assert (
        visitor.get(
            f"{API}/inventory/facets", params={"market_id": world.market_id}
        ).status_code
        == 404
    )


# --- Vendor inventory ------------------------------------------------------------------------


def test_vendor_creates_updates_and_restocks_own_inventory(
    connect, world, clock, db_engine
):
    vendor = connect("vendor@example.com")
    route = f"{API}/inventory/{world.assignment_id}/{world.unstocked}"
    missing_stock = vendor.put(route, json={"selling_price": "50"})
    assert (
        missing_stock.status_code == 422
        and missing_stock.json()["error"]["code"] == "stocked_qty_required"
    )
    created = vendor.put(route, json={"selling_price": "50", "stocked_qty": 6})
    assert created.status_code == 201, created.text
    fresh = created.json()
    assert (
        fresh["stocked_qty"],
        fresh["remaining_qty"],
        fresh["status"],
        fresh["selling_price"],
    ) == (6, 6, "OnSale", "50.00")
    assert (fresh["pending_qty"], fresh["completed_qty"]) == (0, 0)

    updated = vendor.put(route, json={"selling_price": "55.5", "status": "OffSale"})
    assert (
        updated.status_code == 200
        and updated.json()["selling_price"] == "55.50"
        and updated.json()["status"] == "OffSale"
    )
    same_stock = vendor.put(
        route, json={"selling_price": "55.5", "status": "OnSale", "stocked_qty": 6}
    )
    assert same_stock.status_code == 200
    overwrite = vendor.put(route, json={"selling_price": "55.5", "stocked_qty": 9})
    assert (
        overwrite.status_code == 409
        and overwrite.json()["error"]["code"] == "use_restock"
    )
    direct = vendor.put(route, json={"selling_price": "55.5", "remaining_qty": 1})
    assert direct.status_code == 422
    for price in ("-1", "NaN", "100000000.00", "1.234"):
        assert vendor.put(route, json={"selling_price": price}).status_code == 422

    restocked = vendor.post(f"{route}/restock", json={"qty": 4})
    assert restocked.status_code == 200 and (
        restocked.json()["stocked_qty"],
        restocked.json()["remaining_qty"],
    ) == (10, 10)
    assert vendor.post(f"{route}/restock", json={"qty": 0}).status_code == 422
    absent = vendor.post(
        f"{API}/inventory/{world.assignment_id}/{world.foreign}/restock",
        json={"qty": 1},
    )
    assert (
        absent.status_code == 404
        and absent.json()["error"]["code"] == "inventory_not_found"
    )

    managed = vendor.get(
        f"{API}/inventory/manage", params={"assignment_id": world.assignment_id}
    ).json()
    assert {item["product_id"] for item in managed["items"]} == {
        world.guava,
        world.jam,
        world.off_sale,
        world.retired,
        world.unstocked,
    }
    off = vendor.get(f"{API}/inventory/manage", params={"status": "OffSale"}).json()[
        "items"
    ]
    assert [item["product_id"] for item in off] == [world.off_sale]
    options = vendor.get(f"{API}/inventory/manage/options").json()
    assert options["brand_name"] == "拾葉小農"
    assert [item["assignment_id"] for item in options["assignments"]] == [
        world.assignment_id
    ]
    assert world.retired not in {item["product_id"] for item in options["products"]}

    retired = vendor.put(
        f"{API}/inventory/{world.assignment_id}/{world.retired}",
        json={"selling_price": "10"},
    )
    assert (
        retired.status_code == 409
        and retired.json()["error"]["code"] == "product_inactive"
    )
    assert (
        vendor.put(
            f"{API}/inventory/{world.assignment_id}/{world.retired}",
            json={"selling_price": "10", "status": "OffSale"},
        ).status_code
        == 200
    )
    assert_stock_invariant(db_engine)


def test_inventory_writes_check_role_owner_and_market_state(
    connect, world, clock, db_engine
):
    body = {"selling_price": "20", "stocked_qty": 1}
    anonymous = connect().put(
        f"{API}/inventory/{world.assignment_id}/{world.unstocked}", json=body
    )
    assert anonymous.status_code == 401
    customer = connect("customer@example.com")
    assert (
        customer.put(
            f"{API}/inventory/{world.assignment_id}/{world.unstocked}", json=body
        ).status_code
        == 403
    )
    assert customer.get(f"{API}/inventory/manage").status_code == 403

    vendor = connect("vendor@example.com")
    foreign_booth = vendor.put(
        f"{API}/inventory/{world.other_assignment_id}/{world.unstocked}", json=body
    )
    assert (
        foreign_booth.status_code == 403
        and foreign_booth.json()["error"]["code"] == "not_resource_owner"
    )
    assert (
        vendor.post(
            f"{API}/inventory/{world.other_assignment_id}/{world.foreign}/restock",
            json={"qty": 1},
        ).status_code
        == 403
    )
    foreign_product = vendor.put(
        f"{API}/inventory/{world.assignment_id}/{world.foreign}", json=body
    )
    assert (
        foreign_product.status_code == 403
        and foreign_product.json()["error"]["code"] == "product_not_owned"
    )
    assert (
        vendor.put(f"{API}/inventory/999999/{world.unstocked}", json=body).status_code
        == 404
    )
    assert vendor.get(f"{API}/inventory/manage").json()["total"] >= 4
    other_vendor = connect("multi@example.com")
    assert {
        item["product_id"]
        for item in other_vendor.get(f"{API}/inventory/manage").json()["items"]
    } == {world.foreign}

    with Session(db_engine) as db, db.begin():
        db.get(MarketEvent, world.market_id).status = "Finished"
    closed = vendor.post(
        f"{API}/inventory/{world.assignment_id}/{world.guava}/restock", json={"qty": 1}
    )
    assert (
        closed.status_code == 409 and closed.json()["error"]["code"] == "market_closed"
    )
    with Session(db_engine) as db, db.begin():
        db.get(MarketEvent, world.market_id).status = "Ongoing"
        db.get(BoothAssignment, world.assignment_id).status = "Cancelled"
    cancelled = vendor.post(
        f"{API}/inventory/{world.assignment_id}/{world.guava}/restock", json={"qty": 1}
    )
    assert (
        cancelled.status_code == 409
        and cancelled.json()["error"]["code"] == "assignment_inactive"
    )
    assert remaining(db_engine, world.assignment_id, world.guava) == 5


# --- Placing orders --------------------------------------------------------------------------


def test_order_snapshots_prices_totals_and_replays_by_token(
    connect, world, clock, db_engine
):
    customer = connect("customer@example.com")
    token = uuid4()
    placed = order(
        customer, world.assignment_id, (world.jam, 2), (world.guava, 3), token=token
    )
    assert placed.status_code == 201, placed.text
    created = placed.json()
    assert created["status"] == "Pending" and created["total_amount"] == "311.00"
    assert created["order_time"].startswith("2100-02-10T02:30:00")
    assert created["pickup_deadline"].startswith("2100-02-10T02:40:00")
    assert created["completed_time"] is None and created["cancelled_time"] is None
    assert {
        (line["product_id"], line["unit_price"], line["qty"], line["subtotal"])
        for line in created["items"]
    } == {(world.guava, "80.00", 3, "240.00"), (world.jam, "35.50", 2, "71.00")}
    assert remaining(db_engine, world.assignment_id, world.guava) == 2
    assert remaining(db_engine, world.assignment_id, world.jam) == 1

    replay = order(
        customer, world.assignment_id, (world.guava, 3), (world.jam, 2), token=token
    )
    assert (
        replay.status_code == 200 and replay.json()["order_id"] == created["order_id"]
    )
    assert remaining(db_engine, world.assignment_id, world.guava) == 2
    reused = order(customer, world.assignment_id, (world.guava, 1), token=token)
    assert (
        reused.status_code == 409
        and reused.json()["error"]["code"] == "request_token_reused"
    )

    vendor = connect("vendor@example.com")
    assert (
        vendor.put(
            f"{API}/inventory/{world.assignment_id}/{world.guava}",
            json={"selling_price": "99"},
        ).status_code
        == 200
    )
    detail = customer.get(
        f"{API}/orders/{created['order_id']}", params={"scope": "customer"}
    ).json()
    assert (
        next(line for line in detail["items"] if line["product_id"] == world.guava)[
            "unit_price"
        ]
        == "80.00"
    )
    assert detail["total_amount"] == "311.00"
    second = order(customer, world.assignment_id, (world.guava, 1))
    assert second.json()["total_amount"] == "99.00"
    with Session(db_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(CustomerOrder)
                .where(
                    CustomerOrder.user_id == user_id(db, "customer@example.com"),
                    CustomerOrder.status == "Pending",
                )
            )
            == 2
        )
    assert_stock_invariant(db_engine)


def test_order_rejections_roll_back_every_line(connect, world, clock, db_engine):
    customer = connect("customer@example.com")
    before = {
        product: remaining(db_engine, world.assignment_id, product)
        for product in (world.guava, world.jam)
    }

    def rejected(response, status, code):
        assert response.status_code == status, response.text
        assert response.json()["error"]["code"] == code

    # The first line is valid and processed before the second fails: nothing may persist.
    rejected(
        order(customer, world.assignment_id, (world.guava, 2), (world.jam, 4)),
        409,
        "insufficient_stock",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 1), (world.foreign, 1)),
        409,
        "product_unavailable",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 1), (world.off_sale, 1)),
        409,
        "product_unavailable",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 1), (world.retired, 1)),
        409,
        "product_unavailable",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 1), (world.unstocked, 1)),
        409,
        "product_unavailable",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 1), (999_999, 1)),
        404,
        "product_not_found",
    )
    rejected(order(customer, 999_999, (world.guava, 1)), 404, "assignment_not_found")
    duplicate = order(customer, world.assignment_id, (world.guava, 1), (world.guava, 1))
    rejected(duplicate, 422, "invalid_input")
    assert "合併" in duplicate.json()["error"]["details"][0]["message"]
    rejected(
        customer.post(
            f"{API}/orders",
            json={
                "assignment_id": world.assignment_id,
                "request_token": str(uuid4()),
                "items": [],
            },
        ),
        422,
        "invalid_input",
    )
    rejected(
        order(customer, world.assignment_id, (world.guava, 0)), 422, "invalid_input"
    )
    rejected(
        order(connect(), world.assignment_id, (world.guava, 1)),
        401,
        "authentication_required",
    )
    rejected(
        order(connect("vendor@example.com"), world.assignment_id, (world.guava, 1)),
        403,
        "role_required",
    )

    for table, value, code in (
        (BoothAssignment, "Cancelled", "assignment_inactive"),
        (Booth, "Closed", "booth_closed"),
        (VendorProfile, "Inactive", "vendor_inactive"),
        (MarketEvent, "Ready", "market_not_open"),
    ):
        key = {
            BoothAssignment: world.assignment_id,
            Booth: world.booth_id,
            VendorProfile: world.vendor_id,
            MarketEvent: world.market_id,
        }[table]
        with Session(db_engine) as db, db.begin():
            row = db.get(table, key)
            original, row.status = row.status, value
        rejected(order(customer, world.assignment_id, (world.guava, 1)), 409, code)
        with Session(db_engine) as db, db.begin():
            db.get(table, key).status = original

    with Session(db_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(CustomerOrder)
                .where(CustomerOrder.assignment_id == world.assignment_id)
            )
            == 0
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(OrderItem)
                .join(CustomerOrder)
                .where(CustomerOrder.assignment_id == world.assignment_id)
            )
            == 0
        )
    assert {
        product: remaining(db_engine, world.assignment_id, product)
        for product in before
    } == before
    assert order(customer, world.assignment_id, (world.guava, 5)).status_code == 201


def test_business_hours_open_at_start_and_close_at_end(connect, world, clock):
    customer = connect("customer@example.com")
    cases = [
        (datetime(2100, 2, 10, 9, 59, 59, 999999, tzinfo=TAIPEI), 409),
        (datetime(2100, 2, 10, 10, 0, tzinfo=TAIPEI), 201),
        (datetime(2100, 2, 10, 16, 59, 59, 999999, tzinfo=TAIPEI), 201),
        (datetime(2100, 2, 10, 17, 0, tzinfo=TAIPEI), 409),
        (datetime(2100, 2, 11, 2, 0, tzinfo=TAIPEI), 409),
        (datetime(2100, 2, 11, 10, 0, tzinfo=TAIPEI), 201),
    ]
    for instant, expected in cases:
        clock.now = instant
        response = order(customer, world.assignment_id, (world.guava, 1))
        assert response.status_code == expected, (instant, response.text)
        if expected == 409:
            assert response.json()["error"]["code"] == "outside_session"
    # The database clock is UTC: 02:30 UTC is 10:30 in Taipei and inside the session.
    clock.now = datetime(2100, 2, 11, 2, 30, tzinfo=timezone.utc)
    assert order(customer, world.assignment_id, (world.jam, 1)).status_code == 201
    clock.now = datetime(2100, 2, 11, 9, 0, tzinfo=timezone.utc)
    assert (
        order(customer, world.assignment_id, (world.jam, 1)).json()["error"]["code"]
        == "outside_session"
    )


# --- Pickup and cancellation -----------------------------------------------------------------


def test_pickup_within_ten_minutes_and_terminal_states(
    connect, world, clock, db_engine
):
    customer, vendor = connect("customer@example.com"), connect("vendor@example.com")
    first = order(customer, world.assignment_id, (world.guava, 2)).json()["order_id"]
    late = order(customer, world.assignment_id, (world.jam, 1)).json()["order_id"]
    cancelled = order(customer, world.assignment_id, (world.guava, 1)).json()[
        "order_id"
    ]
    assert remaining(db_engine, world.assignment_id, world.guava) == 2

    assert customer.post(f"{API}/orders/{first}/complete").status_code == 403
    assert (
        connect("multi@example.com").post(f"{API}/orders/{first}/complete").status_code
        == 403
    )

    clock.now = OPEN + timedelta(minutes=10)
    done = vendor.post(f"{API}/orders/{first}/complete")
    assert done.status_code == 200 and done.json()["status"] == "Completed"
    assert (
        done.json()["completed_time"].startswith("2100-02-10T02:40:00")
        and done.json()["cancelled_time"] is None
    )
    clock.now = OPEN + timedelta(minutes=12)
    again = vendor.post(f"{API}/orders/{first}/complete")
    assert (
        again.status_code == 200
        and again.json()["completed_time"] == done.json()["completed_time"]
    )
    blocked = customer.post(
        f"{API}/orders/{first}/cancel", params={"scope": "customer"}
    )
    assert (
        blocked.status_code == 409
        and blocked.json()["error"]["code"] == "order_completed"
    )

    clock.now = OPEN + timedelta(minutes=10, microseconds=1)
    expired = vendor.post(f"{API}/orders/{late}/complete")
    assert (
        expired.status_code == 409
        and expired.json()["error"]["code"] == "order_expired"
    )
    with Session(db_engine) as db:
        stale = db.get(CustomerOrder, late)
        assert (
            stale.status == "Cancelled"
            and stale.completed_time is None
            and stale.cancelled_time >= stale.order_time
        )
    assert remaining(db_engine, world.assignment_id, world.jam) == 3

    gone = customer.post(
        f"{API}/orders/{cancelled}/cancel", params={"scope": "customer"}
    )
    assert gone.status_code == 200 and gone.json()["status"] == "Cancelled"
    clock.now = OPEN + timedelta(minutes=30)
    repeat = customer.post(
        f"{API}/orders/{cancelled}/cancel", params={"scope": "customer"}
    )
    assert (
        repeat.status_code == 200
        and repeat.json()["cancelled_time"] == gone.json()["cancelled_time"]
    )
    vendor_retry = vendor.post(
        f"{API}/orders/{cancelled}/cancel", params={"scope": "vendor"}
    )
    assert vendor_retry.status_code == 200
    too_late = vendor.post(f"{API}/orders/{cancelled}/complete")
    assert (
        too_late.status_code == 409
        and too_late.json()["error"]["code"] == "order_cancelled"
    )
    assert remaining(db_engine, world.assignment_id, world.guava) == 3
    assert_stock_invariant(db_engine)


def test_cancellation_permissions_follow_order_and_booth_owners(
    connect, world, clock, db_engine
):
    customer = connect("customer@example.com")
    mine = order(customer, world.assignment_id, (world.guava, 1)).json()["order_id"]
    stranger_email = f"buyer-{uuid4().hex[:8]}@example.com"
    registered = connect().post(
        f"{API}/auth/register",
        json={
            "email": stranger_email,
            "user_name": "另一位顧客",
            "password": "AnotherBuyer!2026",
        },
    )
    assert registered.status_code == 201
    stranger = connect(stranger_email, password="AnotherBuyer!2026")

    for client, scope, status in (
        (stranger, "customer", 403),
        (connect("multi@example.com"), "vendor", 403),
        (customer, "vendor", 403),
        (connect(), "customer", 401),
    ):
        response = client.post(f"{API}/orders/{mine}/cancel", params={"scope": scope})
        assert response.status_code == status, (scope, response.text)
        assert (
            client.get(f"{API}/orders/{mine}", params={"scope": scope}).status_code
            == status
        )
    assert customer.post(f"{API}/orders/{mine}/cancel").status_code == 422
    assert (
        customer.get(f"{API}/orders/999999", params={"scope": "customer"}).status_code
        == 404
    )

    by_vendor = connect("vendor@example.com").post(
        f"{API}/orders/{mine}/cancel", params={"scope": "vendor"}
    )
    assert by_vendor.status_code == 200 and by_vendor.json()["status"] == "Cancelled"
    assert remaining(db_engine, world.assignment_id, world.guava) == 5


def test_order_lists_are_scoped_per_workspace(connect, world, clock):
    customer, multi, vendor = (
        connect("customer@example.com"),
        connect("multi@example.com"),
        connect("vendor@example.com"),
    )
    own = order(customer, world.assignment_id, (world.guava, 1)).json()["order_id"]
    multi_buys = order(multi, world.assignment_id, (world.jam, 1)).json()["order_id"]
    multi_sells = order(customer, world.other_assignment_id, (world.foreign, 2)).json()[
        "order_id"
    ]
    customer.post(f"{API}/orders/{own}/cancel", params={"scope": "customer"})

    def listed(client, **params):
        response = client.get(f"{API}/orders", params=params)
        assert response.status_code == 200, response.text
        return [item["order_id"] for item in response.json()["items"]]

    assert set(listed(customer, scope="customer")) >= {own, multi_sells}
    assert multi_buys not in listed(customer, scope="customer")
    assert listed(customer, scope="customer", status="Cancelled") == [own]
    assert listed(multi, scope="customer") == [multi_buys]
    assert listed(multi, scope="vendor") == [multi_sells]
    assert set(listed(vendor, scope="vendor", assignment_id=world.assignment_id)) == {
        own,
        multi_buys,
    }
    assert listed(vendor, scope="vendor", status="Pending") == [multi_buys]
    assert customer.get(f"{API}/orders", params={"scope": "vendor"}).status_code == 403
    assert vendor.get(f"{API}/orders", params={"scope": "customer"}).status_code == 403
    assert customer.get(f"{API}/orders").status_code == 422
    assert (
        connect().get(f"{API}/orders", params={"scope": "customer"}).status_code == 401
    )

    detail = vendor.get(f"{API}/orders/{multi_buys}", params={"scope": "vendor"}).json()
    assert detail["customer_name"] == "多角色試用帳號" and detail["booth_no"] == "C01"
    assert (
        detail["items"][0]["product_id"] == world.jam and detail["is_overdue"] is False
    )
    paged = customer.get(
        f"{API}/orders", params={"scope": "customer", "page_size": 1}
    ).json()
    assert paged["total"] >= 2 and len(paged["items"]) == 1


def test_expiry_job_cancels_overdue_orders_once(connect, world, clock, db_engine):
    customer, vendor = connect("customer@example.com"), connect("vendor@example.com")
    overdue = order(
        customer, world.assignment_id, (world.guava, 2), (world.jam, 1)
    ).json()["order_id"]
    picked = order(customer, world.assignment_id, (world.guava, 1)).json()["order_id"]
    assert vendor.post(f"{API}/orders/{picked}/complete").status_code == 200
    clock.now = OPEN + timedelta(minutes=5)
    fresh = order(customer, world.assignment_id, (world.guava, 1)).json()["order_id"]
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)

    clock.now = OPEN + timedelta(minutes=10)
    assert service.expire_overdue_orders(factory) == 0
    clock.now = OPEN + timedelta(minutes=10, seconds=1)
    flagged = customer.get(
        f"{API}/orders/{overdue}", params={"scope": "customer"}
    ).json()
    assert flagged["status"] == "Pending" and flagged["is_overdue"] is True
    assert service.expire_overdue_orders(factory) == 1
    assert service.expire_overdue_orders(factory) == 0
    with Session(db_engine) as db:
        expired = db.get(CustomerOrder, overdue)
        assert expired.status == "Cancelled" and expired.cancelled_time == clock.now
        assert db.get(CustomerOrder, picked).status == "Completed"
        assert db.get(CustomerOrder, fresh).status == "Pending"
    assert remaining(db_engine, world.assignment_id, world.guava) == 3
    assert remaining(db_engine, world.assignment_id, world.jam) == 3
    assert_stock_invariant(db_engine)


# --- Concurrency with independent PostgreSQL connections ------------------------------------


def wait_until_blocked(engine, waiting_pids: list[int], holder_pid: int) -> None:
    """Every job is waiting on a lock: the holder's, or a job queued ahead of it for the same row."""
    allowed = {holder_pid, *waiting_pids}
    with engine.connect() as observer:
        deadline = monotonic() + 10
        for pid in waiting_pids:
            while True:
                blockers = set(
                    observer.execute(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": pid}
                    ).scalar_one()
                )
                if blockers and blockers <= allowed:
                    break
                assert monotonic() < deadline, (
                    f"backend {pid} never queued behind {holder_pid}"
                )
                sleep(0.02)


def race(engine, holder_lock, *jobs, commit: bool = False):
    """Start jobs in separate sessions, wait until all are queued behind holder_lock, then release it."""
    pids: Queue = Queue()

    def run(job):
        with Session(engine) as db:
            pids.put(db.scalar(select(func.pg_backend_pid())))
            try:
                return job(db)
            except ApiError as error:
                return error.code

    with Session(engine) as holder, ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        holder_lock(holder)
        holder_pid = holder.scalar(select(func.pg_backend_pid()))
        futures = [pool.submit(run, job) for job in jobs]
        try:
            wait_until_blocked(engine, [pids.get(timeout=10) for _ in jobs], holder_pid)
        finally:
            holder.commit() if commit else holder.rollback()
        return [future.result(timeout=20) for future in futures]


def place_as(email: str, assignment_id: int, lines: dict[int, int], token=None):
    draft = OrderDraft(
        assignment_id=assignment_id,
        request_token=token or uuid4(),
        items=[{"product_id": product, "qty": qty} for product, qty in lines.items()],
    )

    def job(db: Session):
        user = db.scalar(select(AppUser).where(AppUser.email == email))
        placed, created = service.place_order(db, user, draft)
        return placed.order_id, created

    return job


def lock_inventory(assignment_id: int, product_id: int):
    return lambda db: db.execute(
        select(Inventory)
        .where(
            Inventory.assignment_id == assignment_id, Inventory.product_id == product_id
        )
        .with_for_update()
    )


def test_two_customers_race_for_the_last_item(connect, world, clock, db_engine):
    with Session(db_engine) as db, db.begin():
        db.get(Inventory, (world.assignment_id, world.guava)).remaining_qty = 1
        db.get(Inventory, (world.assignment_id, world.guava)).stocked_qty = 1
    results = race(
        db_engine,
        lock_inventory(world.assignment_id, world.guava),
        place_as("customer@example.com", world.assignment_id, {world.guava: 1}),
        place_as("multi@example.com", world.assignment_id, {world.guava: 1}),
    )
    winners = [result for result in results if isinstance(result, tuple)]
    assert (
        len(winners) == 1 and winners[0][1] is True and "insufficient_stock" in results
    )
    assert remaining(db_engine, world.assignment_id, world.guava) == 0
    with Session(db_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(CustomerOrder)
                .where(CustomerOrder.assignment_id == world.assignment_id)
            )
            == 1
        )
    assert_stock_invariant(db_engine)


def test_concurrent_requests_with_one_token_create_one_order(
    connect, world, clock, db_engine
):
    token = uuid4()
    job = place_as(
        "customer@example.com",
        world.assignment_id,
        {world.guava: 2, world.jam: 1},
        token,
    )
    results = race(
        db_engine, lock_inventory(world.assignment_id, world.guava), job, job
    )
    assert len({order_id for order_id, _ in results}) == 1
    assert sorted(created for _, created in results) == [False, True]
    assert remaining(db_engine, world.assignment_id, world.guava) == 3
    assert remaining(db_engine, world.assignment_id, world.jam) == 2
    assert_stock_invariant(db_engine)


@pytest.mark.parametrize("other_commits", [True, False])
def test_token_unique_key_wait_resolves_to_one_order(
    connect, world, clock, db_engine, other_commits
):
    """Another transaction inserted the same token without touching this inventory row.

    The order insert waits on the unique index. If the other transaction commits, the insert fails,
    rolls back without decrementing and replays the committed order; if it rolls back, the order is created.
    """
    token = uuid4()
    holder_order: list[int] = []

    def holder(db: Session):
        row = CustomerOrder(
            user_id=user_id(db, "customer@example.com"),
            assignment_id=world.assignment_id,
            order_time=OPEN,
            status="Pending",
            total_amount=Decimal("80.00"),
            request_token=token,
        )
        db.add(row)
        db.flush()
        db.add(
            OrderItem(
                order_id=row.order_id,
                product_id=world.guava,
                unit_price=Decimal("80.00"),
                qty=1,
            )
        )
        db.flush()
        holder_order.append(row.order_id)

    job = place_as("customer@example.com", world.assignment_id, {world.guava: 1}, token)
    [result] = race(db_engine, holder, job, commit=other_commits)
    if other_commits:
        assert result == (holder_order[0], False)
        assert (
            remaining(db_engine, world.assignment_id, world.guava) == 5
        )  # the job decremented nothing
        with Session(db_engine) as db, db.begin():
            db.get(
                Inventory, (world.assignment_id, world.guava)
            ).remaining_qty = 4  # the holder's share
    else:
        assert result[1] is True and result[0] != holder_order[0]
        assert remaining(db_engine, world.assignment_id, world.guava) == 4
    with Session(db_engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(CustomerOrder)
                .where(CustomerOrder.request_token == token)
            )
            == 1
        )
    assert_stock_invariant(db_engine)


def test_concurrent_complete_and_cancel_leave_one_terminal_state(
    connect, world, clock, db_engine
):
    customer = connect("customer@example.com")
    order_id = order(customer, world.assignment_id, (world.guava, 2)).json()["order_id"]
    clock.now = OPEN + timedelta(minutes=3)

    def complete(db):
        return service.complete_order(
            db,
            db.scalar(select(AppUser).where(AppUser.email == "vendor@example.com")),
            order_id,
        ).status

    def cancel(db):
        user = db.scalar(select(AppUser).where(AppUser.email == "customer@example.com"))
        return service.cancel_order(db, user, order_id, OrderScope.CUSTOMER).status

    holder = lambda db: db.execute(
        select(CustomerOrder)
        .where(CustomerOrder.order_id == order_id)
        .with_for_update()
    )
    results = race(db_engine, holder, complete, cancel)
    assert sorted(results) in (
        ["Completed", "order_completed"],
        ["Cancelled", "order_cancelled"],
    )
    with Session(db_engine) as db:
        final = db.get(CustomerOrder, order_id)
        if final.status == "Completed":
            assert final.completed_time == clock.now and final.cancelled_time is None
            assert (
                db.get(Inventory, (world.assignment_id, world.guava)).remaining_qty == 3
            )
        else:
            assert final.cancelled_time == clock.now and final.completed_time is None
            assert (
                db.get(Inventory, (world.assignment_id, world.guava)).remaining_qty == 5
            )
    assert_stock_invariant(db_engine)


def test_opposite_line_order_does_not_deadlock(connect, world, clock, db_engine):
    with Session(db_engine) as db, db.begin():
        for product in (world.guava, world.jam):
            row = db.get(Inventory, (world.assignment_id, product))
            row.stocked_qty = row.remaining_qty = 40

    def fresh(email, lines):
        def run():
            for _ in range(15):
                with Session(db_engine) as db:
                    place_as(email, world.assignment_id, lines)(db)

        return run

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(fresh("customer@example.com", {world.guava: 1, world.jam: 1})),
            pool.submit(fresh("multi@example.com", {world.jam: 1, world.guava: 1})),
        ]
        for future in futures:
            future.result(timeout=60)
    assert remaining(db_engine, world.assignment_id, world.guava) == 10
    assert remaining(db_engine, world.assignment_id, world.jam) == 10
    assert_stock_invariant(db_engine)


# --- Module A and B integration --------------------------------------------------------------


def market_hooks() -> MarketIntegrations:
    return MarketIntegrations(
        cancel_pending_orders=service.cancel_pending_market_orders
    )


def test_market_cancellation_hook_cancels_pending_orders_and_restocks(
    connect, world, clock, db_engine
):
    customer, vendor = connect("customer@example.com"), connect("vendor@example.com")
    pending = order(
        customer, world.assignment_id, (world.guava, 2), (world.jam, 1)
    ).json()["order_id"]
    other = order(customer, world.other_assignment_id, (world.foreign, 3)).json()[
        "order_id"
    ]
    picked = order(customer, world.assignment_id, (world.guava, 1)).json()["order_id"]
    assert vendor.post(f"{API}/orders/{picked}/complete").status_code == 200

    organizer = connect("organizer@example.com", market_hooks())
    cancelled = organizer.patch(
        f"{API}/markets/{world.market_id}/status", json={"status": "Cancelled"}
    )
    assert cancelled.status_code == 200, cancelled.text
    with Session(db_engine) as db:
        for order_id in (pending, other):
            row = db.get(CustomerOrder, order_id)
            assert (
                row.status == "Cancelled"
                and row.cancelled_time == clock.now
                and row.completed_time is None
            )
        assert db.get(CustomerOrder, picked).status == "Completed"
    assert remaining(db_engine, world.assignment_id, world.guava) == 4
    assert remaining(db_engine, world.assignment_id, world.jam) == 3
    assert remaining(db_engine, world.other_assignment_id, world.foreign) == 4
    assert_stock_invariant(db_engine)


def test_market_cancellation_rolls_back_when_restock_fails(
    connect, world, clock, db_engine
):
    customer = connect("customer@example.com")
    first = order(customer, world.assignment_id, (world.guava, 2)).json()["order_id"]
    second = order(customer, world.other_assignment_id, (world.foreign, 1)).json()[
        "order_id"
    ]
    with Session(db_engine) as db, db.begin():
        # Corrupt the second booth's stock so that returning the quantity would exceed stocked_qty.
        db.get(Inventory, (world.other_assignment_id, world.foreign)).remaining_qty = 4
    organizer = connect("organizer@example.com", market_hooks())
    failed = organizer.patch(
        f"{API}/markets/{world.market_id}/status", json={"status": "Cancelled"}
    )
    assert (
        failed.status_code == 409
        and failed.json()["error"]["code"] == "order_inventory_inconsistent"
    )
    with Session(db_engine) as db:
        assert db.get(MarketEvent, world.market_id).status == "Ongoing"
        assert {db.get(CustomerOrder, item).status for item in (first, second)} == {
            "Pending"
        }
    assert remaining(db_engine, world.assignment_id, world.guava) == 3


def cancel_assignment_like_b(engine, market_id: int, assignment_id: int) -> int:
    """B's contract: lock the market and the assignment, cancel it, let C cancel orders in the same transaction."""
    with Session(engine) as db, db.begin():
        db.execute(
            select(MarketEvent)
            .where(MarketEvent.market_id == market_id)
            .with_for_update()
        )
        assignment = db.scalars(
            select(BoothAssignment)
            .where(BoothAssignment.assignment_id == assignment_id)
            .with_for_update()
        ).one()
        assignment.status = "Cancelled"
        return service.cancel_pending_assignment_orders(db, assignment_id)


def test_assignment_cancellation_hook_for_module_b(connect, world, clock, db_engine):
    customer, vendor = connect("customer@example.com"), connect("vendor@example.com")
    pending = order(customer, world.assignment_id, (world.guava, 2)).json()["order_id"]
    untouched = order(customer, world.other_assignment_id, (world.foreign, 1)).json()[
        "order_id"
    ]
    picked = order(customer, world.assignment_id, (world.jam, 1)).json()["order_id"]
    assert vendor.post(f"{API}/orders/{picked}/complete").status_code == 200

    with Session(db_engine) as db, db.begin():
        db.get(Inventory, (world.assignment_id, world.guava)).remaining_qty = 5
    with pytest.raises(ApiError) as failure:
        cancel_assignment_like_b(db_engine, world.market_id, world.assignment_id)
    assert failure.value.code == "order_inventory_inconsistent"
    with Session(db_engine) as db, db.begin():
        assert db.get(BoothAssignment, world.assignment_id).status == "Active"
        assert db.get(CustomerOrder, pending).status == "Pending"
        db.get(Inventory, (world.assignment_id, world.guava)).remaining_qty = 3

    assert (
        cancel_assignment_like_b(db_engine, world.market_id, world.assignment_id) == 1
    )
    with Session(db_engine) as db:
        assert db.get(CustomerOrder, pending).status == "Cancelled"
        assert db.get(CustomerOrder, pending).cancelled_time == clock.now
        assert db.get(CustomerOrder, picked).status == "Completed"
        assert db.get(CustomerOrder, untouched).status == "Pending"
    assert remaining(db_engine, world.assignment_id, world.guava) == 5
    assert (
        cancel_assignment_like_b(db_engine, world.market_id, world.assignment_id) == 0
    )
    after = order(customer, world.assignment_id, (world.guava, 1))
    assert (
        after.status_code == 409
        and after.json()["error"]["code"] == "assignment_inactive"
    )
    assert_stock_invariant(db_engine)


def test_expiry_completion_and_manual_cancel_compete_once(
    connect, world, clock, db_engine
):
    customer = connect("customer@example.com")
    oid = order(customer, world.assignment_id, (world.guava, 2)).json()["order_id"]
    clock.now = OPEN + timedelta(minutes=10, seconds=1)
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)

    def terminate(email, complete):
        with factory() as db:
            user = db.scalar(select(AppUser).where(AppUser.email == email))
            try:
                if complete:
                    return service.complete_order(db, user, oid).status
                return service.cancel_order(db, user, oid, OrderScope.CUSTOMER).status
            except ApiError as error:
                return error.code

    with Session(db_engine) as holder, ThreadPoolExecutor(max_workers=3) as pool:
        holder.execute(
            select(MarketEvent)
            .where(MarketEvent.market_id == world.market_id)
            .with_for_update()
        )
        futures = [
            pool.submit(terminate, "vendor@example.com", True),
            pool.submit(terminate, "customer@example.com", False),
            pool.submit(service.expire_overdue_orders, factory),
        ]
        try:
            deadline = monotonic() + 10
            with db_engine.connect() as observer:
                while (
                    observer.scalar(
                        text(
                            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND cardinality(pg_blocking_pids(pid))>0"
                        )
                    )
                    < 3
                ):
                    assert monotonic() < deadline, (
                        "three terminal operations did not wait concurrently"
                    )
                    sleep(0.02)
        finally:
            holder.rollback()
        results = [f.result(timeout=20) for f in futures]
    assert results[0] in ("order_expired", "order_cancelled")
    assert results[1] == "Cancelled" and results[2] in (0, 1)
    with Session(db_engine) as db:
        final = db.get(CustomerOrder, oid)
        assert (
            final.status == "Cancelled"
            and final.cancelled_time == clock.now
            and final.completed_time is None
        )
    assert remaining(db_engine, world.assignment_id, world.guava) == 5
    assert service.expire_overdue_orders(factory) == 0
    assert_stock_invariant(db_engine)
