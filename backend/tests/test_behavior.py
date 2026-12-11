from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.errors import AutoReconnect

from app.main import create_app
from app.modules.behavior.store import BehaviorStore
from test_orders import world, clock, connect


@pytest.fixture
def mongo_store(monkeypatch):
    import os
    if not os.getenv("TEST_MONGO_HOST"):
        pytest.skip("Set TEST_MONGO_HOST to run actual MongoDB tests")
    monkeypatch.setenv("MONGO_HOST", os.environ["TEST_MONGO_HOST"])
    monkeypatch.setenv("MONGO_DATABASE", f"behavior_test_{uuid4().hex}")
    store = BehaviorStore()
    store.initialize()
    try:
        yield store
    finally:
        store.client.drop_database(store.collection.database.name)
        store.close()


def test_real_observations_and_dedup(db_engine, mongo_store):
    with TestClient(create_app()) as client:
        event = dict(event_id=str(uuid4()), session_id=str(uuid4()), action="search_market", keyword="不存在", result_count=0)
        for _ in range(2):
            assert client.post("/api/v1/behavior/events", json=event).status_code == 204
        collection = client.app.state.behavior.collection
        assert collection.count_documents({}) == 1
        row = collection.find_one()
        assert row["result_count"] == 0 and row["user_id"] is None
        assert isinstance(row["timestamp"], datetime) and row["timestamp"].utcoffset().total_seconds() == 0
        assert "order_id" not in row and "password" not in row
        assert client.post("/api/v1/behavior/events", json={**event, "action": "place_order"}).status_code == 422
        assert client.post("/api/v1/behavior/events", json={**event, "market_id": 2**80}).status_code == 422
        assert client.post("/api/v1/auth/login", json={"email": "customer@example.com", "password": "MarketDemo!2026"}).status_code == 200
        assert client.post("/api/v1/behavior/events", json={**event, "event_id": str(uuid4())}).status_code == 204
        assert collection.count_documents({"user_id": {"$ne": None}}) == 1
        aggregate = list(collection.aggregate([{"$group": {"_id": "$action", "count": {"$sum": 1}}}]))
        assert aggregate == [{"_id": "search_market", "count": 2}]
        assert any(index.get("unique") for index in collection.list_indexes())


def test_unavailable_mongo_does_not_fail_primary_api(db_engine, monkeypatch):
    monkeypatch.setenv("MONGO_HOST", "127.0.0.1")
    monkeypatch.setenv("MONGO_PORT", "1")
    with TestClient(create_app()) as client:
        response = client.post("/api/v1/behavior/events", json=dict(
            event_id=str(uuid4()), session_id=str(uuid4()), action="search_market", result_count=0))
        assert response.status_code == 204
        assert client.get("/api/v1/health").status_code == 200
        assert client.post("/api/v1/auth/login", json={"email": "organizer@example.com", "password": "MarketDemo!2026"}).status_code == 200
        assert client.post("/api/v1/venues", json={"venue_name": "Mongo outage", "address": "示範路"}).status_code == 201


def test_committed_order_events_are_idempotent(world, clock, mongo_store, connect):
    buyer = connect("customer@example.com")
    vendor = connect("vendor@example.com")
    collection = buyer.app.state.behavior.collection
    payload = dict(assignment_id=world.assignment_id, request_token=str(uuid4()), items=[dict(product_id=world.guava, qty=1)])
    created = buyer.post("/api/v1/orders", json=payload)
    assert created.status_code == 201, created.text
    order_id = created.json()["order_id"]
    assert buyer.post("/api/v1/orders", json=payload).status_code == 200
    assert collection.count_documents({"action": "place_order"}) == 1
    failed = {**payload, "request_token": str(uuid4()), "items": [dict(product_id=world.guava, qty=999)]}
    assert buyer.post("/api/v1/orders", json=failed).status_code == 409
    assert collection.count_documents({"action": "place_order"}) == 1
    for _ in range(2):
        assert vendor.post(f"/api/v1/orders/{order_id}/complete").status_code == 200
    assert collection.count_documents({"action": "complete_order"}) == 1


def test_order_commit_survives_unavailable_mongo(world, clock, connect, monkeypatch):
    monkeypatch.setenv("MONGO_HOST", "127.0.0.1")
    monkeypatch.setenv("MONGO_PORT", "1")
    buyer = connect("customer@example.com")
    payload = dict(assignment_id=world.assignment_id, request_token=str(uuid4()), items=[dict(product_id=world.guava, qty=1)])
    placed = buyer.post("/api/v1/orders", json=payload)
    assert placed.status_code == 201, placed.text
    assert buyer.post("/api/v1/orders", json=payload).status_code == 200
    assert placed.json()["total_amount"] == "80.00"
