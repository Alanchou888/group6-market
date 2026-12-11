"""Reproducible coursework data. Run only in an explicitly confirmed empty/demo database."""
import argparse
import json
import random
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from app.core.config import TAIPEI
from app.db.models import (
    AppUser, UserRole, Venue, MarketEvent, EventSession, VendorProfile, ProductCategory,
    Product, Booth, BoothApplication, BoothAssignment, Inventory, CustomerOrder, OrderItem,
)
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore
from app.modules.accounts.security import passwords
from app.seed import DEMO_PASSWORD, seed_demo

PROFILES = {"small": (8, 12, 100, 15), "full": (100, 300, 5000, 100), "benchmark": (200, 300, 5000, 250)}


def add_rows(db, model, rows, key):
    return list(db.scalars(insert(model).returning(key, sort_by_parameter_order=True), rows))


def generate(db, profile):
    markets_count, vendors_count, buyers_count, orders_per_booth = PROFILES[profile]
    if db.scalar(select(MarketEvent.market_id).where(MarketEvent.market_name.like("資料實驗集 %"))):
        raise ValueError("Dataset already exists. Restore to a new database to use another profile.")
    seed_demo(db)
    rng = random.Random(60061211)
    password_hash = passwords.hash(DEMO_PASSWORD)
    users = add_rows(db, AppUser, [dict(user_name=f"合成會員{i}", email=f"final-{i}@example.test",
                                      password_hash=password_hash) for i in range(buyers_count + vendors_count)], AppUser.user_id)
    buyers, vendor_users = users[:buyers_count], users[buyers_count:]
    db.execute(insert(UserRole), [dict(user_id=u, role="Customer") for u in users]
               + [dict(user_id=u, role="Vendor") for u in vendor_users])
    vendors = add_rows(db, VendorProfile, [dict(user_id=u, brand_name=f"合成品牌{i:03}", phone="0900000000")
                                           for i, u in enumerate(vendor_users)], VendorProfile.vendor_id)
    categories = add_rows(db, ProductCategory, [dict(category_name=f"實驗分類 {n}") for n in ("蔬果", "飲品", "烘焙", "陶器", "織品")], ProductCategory.category_id)
    products = {}
    for v in vendors:
        rows = [dict(vendor_id=v, category_id=categories[i % 5], product_name=f"合成商品 {v}-{i}",
                     base_price=Decimal([50, 90, 140, 450, 320][i % 5]) + rng.randrange(20)) for i in range(10)]
        ids = add_rows(db, Product, rows, Product.product_id)
        products[v] = [(p, row["base_price"], row["category_id"]) for p, row in zip(ids, rows)]
    venues = add_rows(db, Venue, [dict(venue_name=f"合成展示場地 {n:02}", address=f"模擬地區 {n:02} 號，非實際地址")
                                 for n in range(30 if profile != "small" else 3)], Venue.venue_id)
    for m in range(markets_count):
        day = date(2025, 1, 4) + timedelta(days=(m // len(venues)) * 7 + (m % 3 == 0))
        opening = datetime.combine(day, time(10), TAIPEI)
        market = MarketEvent(venue_id=venues[m % len(venues)], market_name=f"資料實驗集 {profile} {m:03}",
                             start_date=day, end_date=day, application_start=opening-timedelta(days=30),
                             application_end=opening-timedelta(days=1), status="Finished")
        db.add(market)
        db.flush()
        db.add(EventSession(market_id=market.market_id, session_date=day, start_time=time(10), end_time=time(18)))
        for n in range(min(10, vendors_count)):
            vendor = vendors[(m * 7 + n) % len(vendors)]
            booth = Booth(market_id=market.market_id, booth_no=f"F{n:02}", rental_fee=350)
            application = BoothApplication(market_id=market.market_id, vendor_id=vendor, status="Approved",
                                           apply_time=opening-timedelta(days=10))
            db.add_all([booth, application])
            db.flush()
            assignment = BoothAssignment(booth_id=booth.booth_id, application_id=application.application_id,
                                         assigned_time=opening-timedelta(hours=18))
            db.add(assignment)
            db.flush()
            orders, lines = [], []
            sold = Counter()
            # Every fourth booth intentionally has low demand. Other booths vary by market scale.
            amount = max(2, int(orders_per_booth * ([.25, .75, 1, 2][m % 4])))
            for i in range(amount):
                when = opening + timedelta(minutes=int(rng.triangular(0, 470, 150)))
                completed = rng.random() > .13
                count = rng.choice([1, 2, 2, 3])
                picked = rng.sample(products[vendor][:5], count)
                detail = [(p, price, rng.randint(1, 3)) for p, price, _ in picked]
                total = sum(price * qty for _, price, qty in detail)
                buyer = buyers[min(len(buyers)-1, int(rng.paretovariate(1.3) * 30) % len(buyers))] if rng.random() < .65 else rng.choice(buyers)
                orders.append(dict(user_id=buyer, assignment_id=assignment.assignment_id,
                                   request_token=uuid5(NAMESPACE_URL, f"final/{profile}/{m}/{n}/{i}"),
                                   order_time=when, total_amount=total, status="Completed" if completed else "Cancelled",
                                   completed_time=when+timedelta(minutes=4) if completed else None,
                                   cancelled_time=None if completed else when+timedelta(minutes=10)))
                lines.append(detail)
                if completed:
                    sold.update({p: qty for p, _, qty in detail})
            order_ids = list(db.scalars(insert(CustomerOrder).returning(CustomerOrder.order_id, sort_by_parameter_order=True),
                                       orders, execution_options={"render_nulls": True}))
            db.execute(insert(OrderItem), [dict(order_id=oid, product_id=p, unit_price=price, qty=qty)
                                          for oid, detail in zip(order_ids, lines) for p, price, qty in detail])
            db.execute(insert(Inventory), [dict(assignment_id=assignment.assignment_id, product_id=p, selling_price=price,
                                               stocked_qty=sold[p]+20, remaining_qty=20) for p, price, _ in products[vendor][:5]])


def generate_behavior(engine, profile):
    store = BehaviorStore(timeout_ms=60000)
    store.initialize()
    if store.collection is None:
        raise ValueError("MONGO_HOST is required")
    target = {"small": 3000, "full": 350000, "benchmark": 500000}[profile]
    rng = random.Random(60061212)
    with engine.connect() as db:
        rows = db.execute(text("""SELECT p.product_id,p.vendor_id,p.category_id,b.market_id, a.assignment_id
            FROM inventory i JOIN product p USING(product_id)
            JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id)
            JOIN market_event m USING(market_id) WHERE m.market_name LIKE '資料實驗集 %'""")).mappings().all()
        users = list(db.scalars(select(AppUser.user_id).where(AppUser.email.like("final-%@example.test"))))
    from pymongo import UpdateOne
    for offset in range(0, target, 1000):
        operations = []
        for i in range(offset, min(target, offset+1000)):
            row = dict(rows[int(rng.paretovariate(1.4) * 10) % len(rows)])
            action = rng.choices(["search_market", "search_product", "view_market", "view_product", "view_vendor"], [1, 3, 2, 5, 1])[0]
            when = datetime(2025, 1, 1, tzinfo=TAIPEI) + timedelta(days=rng.randrange(60), hours=int(rng.triangular(8, 23, 19)), minutes=rng.randrange(60))
            user = rng.choice(users) if i % 3 else None
            document = dict(event_id=f"synthetic:{profile}:{i}", action=action, timestamp=when.astimezone(timezone.utc),
                            session_id=f"synthetic-session:{i // 7}", user_id=user, dataset=profile, synthetic=True)
            if action.startswith("search"):
                document.update(keyword=rng.choices(["芭樂", "陶器", "咖啡", "無麩質", "手作"], [5, 3, 4, 2, 1])[0], result_count=rng.choice([0, 0, 3, 8, 20]), filters={})
            elif action == "view_product":
                document.update(row)
            elif action == "view_market":
                document["market_id"] = row["market_id"]
            else:
                document["vendor_id"] = row["vendor_id"]
            operations.append(UpdateOne({"event_id": document["event_id"]}, {"$setOnInsert": document}, upsert=True))
        store.collection.bulk_write(operations, ordered=False)
    store.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--confirm-database", required=True)
    parser.add_argument("--behavior-only", action="store_true")
    args = parser.parse_args()
    engine = make_engine()
    if args.confirm_database != engine.url.database or not args.confirm_database.endswith(("_demo", "_test", "_benchmark")):
        parser.error("Explicitly confirm a *_demo, *_test or *_benchmark database")
    if not args.behavior_only:
        with Session(engine) as db, db.begin():
            generate(db, args.profile)
    generate_behavior(engine, args.profile)
    engine.dispose()
    print(json.dumps({"profile": args.profile, "status": "generated"}))


if __name__ == "__main__":
    main()
