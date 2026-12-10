"""Build a reproducible 20-week synthetic sales history in an isolated PostgreSQL database."""
import argparse
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5
from sqlalchemy import create_engine, insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.core.enums import Role
from app.seed import account, record, DEMO_PASSWORD, TAIPEI
from app.modules.accounts.models import AppUser
from app.modules.markets.models import MarketEvent, EventSession
from app.modules.orders.models import CustomerOrder, OrderItem, Inventory
from app.modules.vendor_booth.models import Booth, BoothApplication, BoothAssignment, Product, ProductCategory, VendorProfile
from app.modules.venues.models import Venue


def generate(db):
    db.execute(text("SELECT pg_advisory_xact_lock(1490373125)"))
    rng = random.Random(6006)
    venue = record(db, Venue, {"venue_name": "花博公園長廊廣場"}, postal_code="104", address="臺北市中山區玉門街1號")
    category = record(db, ProductCategory, {"category_name": "農產"})
    buyers = [account(db, f"模擬顧客{i}", f"buyer{i}@example.test", DEMO_PASSWORD, (Role.CUSTOMER,)) for i in range(25)]
    vendors = []
    for n in range(5):
        user = account(db, f"模擬農戶{n}", f"farm{n}@example.test", DEMO_PASSWORD, (Role.VENDOR,))
        vendor = record(db, VendorProfile, {"user_id": user.user_id}, brand_name=user.user_name, phone="0900000000")
        product = record(db, Product, {"vendor_id":vendor.vendor_id,"product_name":["芭樂","番茄","地瓜","柳丁","香蕉"][n]},
                         category_id=category.category_id, base_price=Decimal(45+n*10))
        vendors.append((vendor, product))
    for week in range(20):
        day = date(2025, 1, 4) + timedelta(weeks=week)
        opening = datetime.combine(day, time(10), TAIPEI)
        name = f"臺北花博農民市集（合成場次 {week+1:02}）"
        if db.scalar(select(MarketEvent.market_id).where(MarketEvent.market_name == name)):
            continue
        rng.seed(6006+week)
        market = record(db, MarketEvent, {"market_name":name}, venue_id=venue.venue_id, start_date=day,
                        end_date=day, application_start=opening-timedelta(days=20),
                        application_end=opening-timedelta(days=1), status="Finished")
        record(db, EventSession, {"market_id":market.market_id,"session_date":day,"start_time":time(10)},end_time=time(18))
        for n,(vendor, product) in enumerate(vendors):
            booth = record(db, Booth, {"market_id":market.market_id,"booth_no":f"A{n+1}"}, rental_fee=350)
            application = record(db, BoothApplication, {"market_id":market.market_id,"vendor_id":vendor.vendor_id},
                                 status="Approved", apply_time=opening-timedelta(days=10))
            assignment = record(db, BoothAssignment, {"booth_id":booth.booth_id}, application_id=application.application_id,
                                assigned_time=opening-timedelta(hours=18))
            orders, quantities, sold = [], [], 0
            for i in range(100):
                qty = rng.randint(1,3)
                when = opening+timedelta(minutes=rng.randrange(470))
                completed = i % 10 != 0
                sold += qty if completed else 0
                quantities.append(qty)
                orders.append(dict(user_id=rng.choice(buyers).user_id, assignment_id=assignment.assignment_id,
                                   request_token=uuid5(NAMESPACE_URL,f"group6/d/{week}/{n}/{i}"),
                                   order_time=when, status="Completed" if completed else "Cancelled",
                                   completed_time=when+timedelta(minutes=4) if completed else None,
                                   cancelled_time=None if completed else when+timedelta(minutes=2),
                                   total_amount=qty*product.base_price))
            record(db, Inventory, {"assignment_id":assignment.assignment_id,"product_id":product.product_id},
                   stocked_qty=sold+20, remaining_qty=20, selling_price=product.base_price)
            ids=db.scalars(insert(CustomerOrder).returning(CustomerOrder.order_id,sort_by_parameter_order=True),
                           orders, execution_options={"render_nulls":True}).all()
            db.execute(insert(OrderItem),[dict(order_id=oid, product_id=product.product_id,
                                               unit_price=product.base_price,qty=q) for oid,q in zip(ids,quantities,strict=True)])


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url",required=True)
    url=make_url(parser.parse_args().database_url)
    if url.get_backend_name()!="postgresql" or not (url.database or "").endswith("_test"):
        parser.error("請明確指定獨立的 PostgreSQL *_test 資料庫。")
    with Session(create_engine(url)) as session, session.begin():
        generate(session)
