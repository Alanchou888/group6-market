"""Module C wired into the served app: A's market cancellation and B's assignment release.

These tests drive the production assembly `app.main.app`, not `create_app()` with test-only
callbacks, so they fail if the served app stops passing C's callbacks to A or B. Every record is
created through the A, B and C APIs. Only C's service clock is pinned (to a market hour in 2100);
A and B keep using the database clock, as they do in production.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BoothAssignment, CustomerOrder, Inventory, MarketEvent
from app.main import app as served_app, create_app
from app.modules.orders import service
from app.modules.orders.service import cancel_pending_assignment_orders, cancel_pending_market_orders
from app.seed import DEMO_PASSWORD
from test_orders import API, OPEN, Clock, assert_stock_invariant


def error_code(response):
    return response.json()["error"]["code"]


def test_served_app_attaches_c_callbacks_and_create_app_stays_bare():
    market = served_app.state.market_integrations
    vendor_booth = served_app.state.vendor_booth_integrations
    assert market.cancel_pending_orders is cancel_pending_market_orders
    assert vendor_booth.cancel_pending_assignment_orders is cancel_pending_assignment_orders
    from app.modules.operations.service import validate_equipment_dates
    assert market.validate_equipment_dates is validate_equipment_dates
    bare = create_app()
    assert bare.state.market_integrations.cancel_pending_orders is None
    assert bare.state.vendor_booth_integrations.cancel_pending_assignment_orders is None


@pytest.fixture
def served(db_engine, monkeypatch):
    """Sign in on the served app; one client per account so cookies never mix."""
    monkeypatch.setattr(service, "current_time", Clock(OPEN))
    with TestClient(served_app) as lifespan_client:
        def sign_in(email: str) -> TestClient:
            client = TestClient(lifespan_client.app)
            signed = client.post(f"{API}/auth/login", json={"email": email, "password": DEMO_PASSWORD})
            assert signed.status_code == 200, signed.text
            return client

        yield sign_in


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


@dataclass
class Stall:
    vendor: TestClient
    assignment_id: int
    products: dict[str, int]


@dataclass
class Scene:
    organizer: TestClient
    customer: TestClient
    market_id: int
    stalls: list[Stall]


def brand(client: TestClient, name: str) -> None:
    if client.get(f"{API}/vendors/me").status_code == 404:
        ok(client.post(f"{API}/vendors", json={"brand_name": name, "phone": "0911-222333"}), 201)


def ongoing_market(sign_in, name: str, vendors: list[tuple[str, str]]) -> Scene:
    """Build an Ongoing market through A and B, then stock it through C. Every vendor gets one booth."""
    organizer = sign_in("organizer@example.com")
    venue_id = ok(organizer.post(f"{API}/venues", json={
        "venue_name": f"{name}場地", "address": "臺北市整合路 6 號", "postal_code": "100",
    }), 201)["venue_id"]
    # B accepts applications only inside the application window, measured by the database clock.
    market_id = ok(organizer.post(f"{API}/markets", json={
        "venue_id": venue_id, "market_name": name, "description": "C 整合測試",
        "start_date": "2100-02-10", "end_date": "2100-02-11",
        "application_start": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        "application_end": "2100-02-09T17:00:00+08:00",
    }), 201)["market_id"]
    for day in ("2100-02-10", "2100-02-11"):
        ok(organizer.post(f"{API}/markets/{market_id}/sessions", json={
            "session_date": day, "start_time": "10:00", "end_time": "17:00",
        }), 201)
    ok(organizer.patch(f"{API}/markets/{market_id}/status", json={"status": "Applying"}))
    category_id = ok(organizer.post(f"{API}/products/categories", json={"category_name": f"{name}分類"}), 201)["category_id"]

    stalls = []
    for index, (email, brand_name) in enumerate(vendors, start=1):
        vendor = sign_in(email)
        brand(vendor, brand_name)
        products = {
            label: ok(vendor.post(f"{API}/products", json={
                "category_id": category_id, "product_name": f"{brand_name}{label}", "base_price": "80",
            }), 201)["product_id"]
            for label in ("jam", "tea")
        }
        booth_id = ok(organizer.post(f"{API}/booths", json={
            "market_id": market_id, "booth_no": f"I{index:02d}", "rental_fee": "500",
        }), 201)["booth_id"]
        application_id = ok(vendor.post(f"{API}/applications", json={"market_id": market_id}), 201)["application_id"]
        ok(organizer.patch(f"{API}/applications/{application_id}/review", json={"status": "Approved"}))
        assignment_id = ok(organizer.post(f"{API}/assignments", json={
            "application_id": application_id, "booth_id": booth_id,
        }), 201)["assignment_id"]
        stalls.append(Stall(vendor, assignment_id, products))

    for status in ("Ready", "Ongoing"):
        ok(organizer.patch(f"{API}/markets/{market_id}/status", json={"status": status}))
    for stall in stalls:
        for product_id in stall.products.values():
            ok(stall.vendor.put(f"{API}/inventory/{stall.assignment_id}/{product_id}", json={
                "selling_price": "100", "stocked_qty": 10,
            }), 201)
    return Scene(organizer, sign_in("customer@example.com"), market_id, stalls)


def reserve(scene: Scene, stall: Stall, **quantities: int) -> int:
    return ok(scene.customer.post(f"{API}/orders", json={
        "assignment_id": stall.assignment_id, "request_token": str(uuid4()),
        "items": [{"product_id": stall.products[label], "qty": qty} for label, qty in quantities.items()],
    }), 201)["order_id"]


def remaining(engine, stall: Stall) -> dict[str, tuple[int, int]]:
    with Session(engine) as db:
        return {
            label: (row.stocked_qty, row.remaining_qty)
            for label, product_id in stall.products.items()
            for row in [db.get(Inventory, (stall.assignment_id, product_id))]
        }


@contextmanager
def orders_of(engine, *order_ids: int):
    with Session(engine) as db:
        yield {order.order_id: order for order in db.scalars(
            select(CustomerOrder).where(CustomerOrder.order_id.in_(order_ids)))}


def test_b_cancelling_an_assignment_cancels_its_pending_orders_once(served, db_engine):
    scene = ongoing_market(served, "分配取消整合市集", [("vendor@example.com", "拾葉小農")])
    [stall] = scene.stalls
    pending_a = reserve(scene, stall, jam=2, tea=1)
    pending_b = reserve(scene, stall, jam=3)
    completed = reserve(scene, stall, tea=4)
    done = ok(stall.vendor.post(f"{API}/orders/{completed}/complete"))
    assert done["status"] == "Completed"
    assert remaining(db_engine, stall) == {"jam": (10, 5), "tea": (10, 5)}

    route = f"{API}/assignments/{stall.assignment_id}/cancel"
    released = ok(scene.organizer.post(route))
    assert released["status"] == "Cancelled"

    with orders_of(db_engine, pending_a, pending_b, completed) as orders:
        for order_id in (pending_a, pending_b):
            assert orders[order_id].status == "Cancelled"
            assert orders[order_id].cancelled_time is not None
            assert orders[order_id].completed_time is None
        kept = orders[completed]
        assert kept.status == "Completed" and kept.cancelled_time is None
        assert kept.completed_time.isoformat() == done["completed_time"].replace("Z", "+00:00")
    # Only the four completed tea stay sold; the five jam and one tea of the Pending orders return.
    assert remaining(db_engine, stall) == {"jam": (10, 10), "tea": (10, 6)}
    assert_stock_invariant(db_engine)

    # A second release is refused and restores nothing more.
    again = scene.organizer.post(route)
    assert again.status_code == 409
    assert remaining(db_engine, stall) == {"jam": (10, 10), "tea": (10, 6)}
    # The released stall no longer sells.
    closed = scene.customer.post(f"{API}/orders", json={
        "assignment_id": stall.assignment_id, "request_token": str(uuid4()),
        "items": [{"product_id": stall.products["jam"], "qty": 1}],
    })
    assert closed.status_code == 409 and error_code(closed) == "assignment_inactive"


def test_a_cancelling_a_market_cancels_pending_orders_across_stalls(served, db_engine):
    scene = ongoing_market(served, "市集取消整合市集", [
        ("vendor@example.com", "拾葉小農"), ("multi@example.com", "山邊果醬"),
    ])
    first, second = scene.stalls
    pending_first = reserve(scene, first, jam=2, tea=2)
    pending_second = reserve(scene, second, tea=5)
    completed = reserve(scene, second, jam=1)
    ok(second.vendor.post(f"{API}/orders/{completed}/complete"))
    already_cancelled = reserve(scene, first, jam=1)
    ok(scene.customer.post(f"{API}/orders/{already_cancelled}/cancel", params={"scope": "customer"}))

    cancelled = ok(scene.organizer.patch(f"{API}/markets/{scene.market_id}/status", json={"status": "Cancelled"}))
    assert cancelled["status"] == "Cancelled"

    with orders_of(db_engine, pending_first, pending_second, completed, already_cancelled) as orders:
        for order_id in (pending_first, pending_second):
            assert orders[order_id].status == "Cancelled" and orders[order_id].cancelled_time is not None
        assert orders[completed].status == "Completed" and orders[completed].cancelled_time is None
        assert orders[already_cancelled].status == "Cancelled"
    assert remaining(db_engine, first) == {"jam": (10, 10), "tea": (10, 10)}
    assert remaining(db_engine, second) == {"jam": (10, 9), "tea": (10, 10)}
    assert_stock_invariant(db_engine)
    with Session(db_engine) as db:
        assert db.get(MarketEvent, scene.market_id).status == "Cancelled"
        # A's cancellation leaves B's assignments alone; only their orders were cancelled.
        assert {db.get(BoothAssignment, stall.assignment_id).status for stall in scene.stalls} == {"Active"}

    # The cancelled market neither changes state again nor sells.
    again = scene.organizer.patch(f"{API}/markets/{scene.market_id}/status", json={"status": "Cancelled"})
    assert again.status_code == 200 and again.json()["status"] == "Cancelled"
    assert remaining(db_engine, first) == {"jam": (10, 10), "tea": (10, 10)}
    refused = scene.customer.post(f"{API}/orders", json={
        "assignment_id": first.assignment_id, "request_token": str(uuid4()),
        "items": [{"product_id": first.products["jam"], "qty": 1}],
    })
    assert refused.status_code == 409 and error_code(refused) == "market_not_open"
