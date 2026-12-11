from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.http import ApiError
from app.db.models import MarketEvent
from app.modules.markets.schemas import MarketDraft
from app.modules.markets.service import create_market

API = "/api/v1"


def new_venue(client, name="併行測試場地"):
    result = client.post(f"{API}/venues", json={"venue_name": name, "address": "臺北市測試路 1 號", "postal_code": "100"})
    assert result.status_code == 201, result.text
    return result.json()


def draft(venue_id, name="測試市集", **changes):
    return {
        "venue_id": venue_id, "market_name": name, "description": "本週活動",
        "start_date": "2100-02-10", "end_date": "2100-02-11",
        "application_start": "2100-01-01T10:00:00+08:00", "application_end": "2100-02-09T17:00:00+08:00",
        **changes,
    }


def new_market(client, payload):
    result = client.post(f"{API}/markets", json=payload)
    assert result.status_code == 201, result.text
    return result.json()


def test_venue_lifecycle_and_market_visibility(admin):
    venue = new_venue(admin)
    venue_id = venue["venue_id"]
    venue_url = f"{API}/venues/{venue_id}"
    assert admin.get(venue_url).json()["venue_name"] == venue["venue_name"]
    changed = admin.put(venue_url, json={"venue_name": "場地更新", "address": "測試路 2 號"})
    assert changed.status_code == 200 and changed.json()["address"] == "測試路 2 號"
    market = new_market(admin, draft(venue_id))
    market_url = f"{API}/markets/{market['market_id']}"
    assert market["status"] == "Planning" and admin.get(market_url).status_code == 404
    assert admin.get(venue_url + "/markets").json()["total"] == 1
    assert admin.put(market_url, json=draft(venue_id, "改名市集")).json()["market_name"] == "改名市集"
    assert admin.patch(market_url + "/status", json={"status": "Ready"}).status_code == 409
    for status in ("Applying", "Ready", "Ongoing", "Finished"):
        transition = admin.patch(market_url + "/status", json={"status": status})
        assert transition.status_code == 200 and transition.json()["status"] == status
    assert admin.get(market_url).json()["status"] == "Finished"
    assert admin.get(f"{API}/markets", params={"q": "改名", "status": "Finished", "date_from": "2100-02-11"}).json()["total"] == 1
    assert admin.get(f"{API}/markets", params={"q": "改名", "date_from": "2100-02-12"}).json()["total"] == 0
    assert admin.patch(venue_url + "/status", json={"status": "Inactive"}).status_code == 200
    assert admin.get(venue_url + "/markets").json()["total"] == 1
    rejected = admin.post(f"{API}/markets", json=draft(venue_id, start_date="2100-02-15", end_date="2100-02-16"))
    assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "inactive_venue"
    assert admin.patch(venue_url + "/status", json={"status": "Active"}).json()["status"] == "Active"


def test_same_venue_inclusive_overlap_and_cancellation(admin):
    venue_id = new_venue(admin)["venue_id"]
    market = new_market(admin, draft(venue_id))
    attempt = admin.post(f"{API}/markets", json=draft(venue_id, "同場地市集", start_date="2100-02-11"))
    assert attempt.status_code == 409 and attempt.json()["error"]["code"] == "venue_date_overlap"
    market_url = f"{API}/markets/{market['market_id']}"
    assert admin.patch(market_url + "/status", json={"status": "Cancelled"}).status_code == 200
    assert admin.get(market_url).json()["status"] == "Cancelled"
    new_market(admin, draft(venue_id, "原日期再舉辦"))
    assert admin.patch(market_url + "/status", json={"status": "Planning"}).status_code == 409


def test_two_independent_connections_cannot_create_conflicting_events(admin, db_engine):
    venue_id = new_venue(admin)["venue_id"]
    ready = Barrier(2)

    def try_create(name):
        with Session(db_engine) as db:
            session_pid = db.scalar(select(func.pg_backend_pid()))
            ready.wait(timeout=10)
            try:
                create_market(db, MarketDraft.model_validate(draft(venue_id, name)))
                return session_pid, "inserted"
            except ApiError as exc:
                return session_pid, exc.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(try_create, ["同時建立甲", "同時建立乙"]))
    assert results[0][0] != results[1][0]
    assert {result for _, result in results} == {"inserted", "venue_date_overlap"}
    with Session(db_engine) as db:
        assert db.scalar(select(func.count()).select_from(MarketEvent).where(MarketEvent.venue_id == venue_id)) == 1


def test_session_rules_and_order_history(admin):
    venue_id = new_venue(admin)["venue_id"]
    market = new_market(admin, draft(venue_id))
    market_url = f"{API}/markets/{market['market_id']}"
    route = market_url + "/sessions"
    session = {"session_date": "2100-02-10", "start_time": "10:00", "end_time": "12:00"}
    for invalid, code in (
        ({**session, "session_date": "2100-02-12"}, "session_outside_market"),
        ({**session, "end_time": "09:00"}, "invalid_input"),
        ({**session, "end_time": "12:00+08:00"}, "invalid_input"),
    ):
        response = admin.post(route, json=invalid)
        assert response.status_code == 422 and response.json()["error"]["code"] == code
    valid = admin.post(route, json=session)
    assert valid.status_code == 201
    session_id = valid.json()["session_id"]
    assert admin.post(route, json={**session, "start_time": "11:00"}).json()["error"]["code"] == "session_overlap"
    assert admin.post(route, json={**session, "start_time": "12:00", "end_time": "13:00"}).status_code == 201
    assert admin.get(route, params={"internal": "true", "on_date": "2100-02-10"}).json()[0]["session_id"] == session_id
    overridden = admin.put(market_url, json=draft(venue_id, application_end="2100-02-10T10:00:00+08:00"))
    assert overridden.status_code == 422 and overridden.json()["error"]["code"] == "application_deadline"
    invalid_date = admin.put(market_url, json=draft(venue_id, start_date="2100-02-11"))
    assert invalid_date.status_code == 422 and invalid_date.json()["error"]["code"] == "session_outside_market"
    blocked_session_market = new_market(admin, draft(
        venue_id, "晚截止", start_date="2100-03-01", end_date="2100-03-01",
        application_end="2100-03-01T12:00:00+08:00",
    ))
    rejected_session = admin.post(f"{API}/markets/{blocked_session_market['market_id']}/sessions", json={**session, "session_date": "2100-03-01"})
    assert rejected_session.status_code == 422 and rejected_session.json()["error"]["code"] == "application_deadline"
    assert admin.put(f"{route}/{session_id}", json={**session, "end_time": "11:00"}).status_code == 200
    assert admin.delete(f"{route}/{session_id}").status_code == 204

    history = admin.get(f"{API}/markets", params={"q": "小農秋收交換會"}).json()["items"][0]
    old_route = f"{API}/markets/{history['market_id']}/sessions"
    old = admin.get(old_route).json()[0]
    protected = admin.delete(f"{old_route}/{old['session_id']}")
    assert protected.status_code == 409 and protected.json()["error"]["code"] == "session_has_orders"
    shifted = admin.put(f"{old_route}/{old['session_id']}", json={
        "session_date": old["session_date"], "start_time": "11:00", "end_time": old["end_time"],
    })
    assert shifted.status_code == 409 and shifted.json()["error"]["code"] == "session_has_orders"


def test_invalid_identifier_is_rejected_before_database_lookup(admin):
    oversized = 1 << 63
    for route in (f"/users/{oversized}", f"/venues/{oversized}", f"/markets/{oversized}", f"/markets/1/sessions/{oversized}"):
        method = admin.delete if "/sessions/" in route else admin.get
        response = method(API + route)
        assert response.status_code == 422 and response.json()["error"]["code"] == "invalid_input"
    assert admin.get(f"{API}/markets", params={"venue_id": oversized}).status_code == 422
    assert admin.post(f"{API}/markets", json=draft(oversized)).status_code == 422


def test_extension_prefixes_advertise_integration_instead_of_returning_sample_data(client):
    registered = client.app.openapi()["paths"]
    # Only module D still answers with the pending placeholder; B and C are implemented.
    for route in ("sponsors", "staff", "equipment", "analytics"):
        response = client.get(f"{API}/{route}")
        assert response.status_code == 501 and response.json()["error"]["code"] == "module_pending"
        assert f"/api/v1/{route}" in registered
    # Module C is implemented: the public catalogue answers and order history requires a member.
    catalogue = client.get(f"{API}/inventory")
    assert catalogue.status_code == 200 and set(catalogue.json()) == {"items", "page", "page_size", "total"}
    orders = client.get(f"{API}/orders", params={"scope": "customer"})
    assert orders.status_code == 401 and orders.json()["error"]["code"] == "authentication_required"
    assert {f"{API}/inventory", f"{API}/orders", f"{API}/orders/{{order_id}}/cancel"} <= set(registered)


def test_module_b_routes_replace_pending_placeholders(client):
    # B 已接手 /vendors、/products、/booths、/applications、/assignments：公開讀取回資料，保護端點要求登入。
    for route in ("vendors", "products", "products/categories"):
        response = client.get(f"{API}/{route}")
        assert response.status_code == 200 and "items" in response.json()
    for route in ("booths", "applications", "assignments"):
        response = client.get(f"{API}/{route}")
        assert response.status_code == 401 and response.json()["error"]["code"] == "authentication_required"
