from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.http import ApiError
from app.modules.markets.models import MarketEvent
from app.modules.operations.models import Equipment, EventEquipment
from app.modules.operations.router import assign_equipment
from app.modules.operations.schemas import Allocation
from app.modules.operations.service import validate_equipment_dates, locked
from conftest import sign_in

API = "/api/v1"


def test_resources_and_sales(admin):
    markets=admin.get(API+"/markets?internal=true").json()["items"]
    past=next(m["market_id"] for m in markets if m["status"]=="Finished")
    ready=next(m["market_id"] for m in markets if m["status"]=="Ready")
    eligible=admin.get(API+"/staff/eligible").json()
    staff=next(u["user_id"] for u in eligible if u["user_name"]=="市集工作人員")
    assert admin.put(f"{API}/staff/markets/{ready}/1",json={"duty":"入口"}).status_code==409
    assert admin.put(f"{API}/staff/markets/{ready}/{staff}",json={"duty":"入口"}).status_code==200
    sponsor=admin.post(API+"/sponsors",json={"sponsor_name":"測試"}).json()["sponsor_id"]
    link=f"{API}/sponsors/markets/{ready}/{sponsor}"
    assert admin.put(link,json={"sponsor_content":"  "}).status_code==422
    assert admin.put(link,json={"sponsor_amount":500}).status_code==200
    assert admin.patch(f"{API}/sponsors/{sponsor}/status",json={"status":"Inactive"}).status_code==200
    assert len(admin.get(f"{API}/sponsors/markets/{ready}").json())==1
    report=admin.get(f"{API}/analytics/markets/{past}/overview").json()
    assert (report["orders"],report["quantity"],float(report["revenue"]))==(1,2,150)
    assert admin.get(f"{API}/analytics/markets/{ready}/overview").json()["orders"]==0
    sign_in(admin,"staff")
    assert {r["market_id"] for r in admin.get(API+"/staff/me").json()}=={ready,past}
    assert admin.get(API+"/sponsors").status_code==403
    sign_in(admin,"vendor")
    assert admin.get(API+"/analytics/vendors/me/sales").json()["quantity"]==2
    sign_in(admin,"multi")
    assert admin.get(API+"/analytics/vendors/me/sales").json()["quantity"]==0
    assert admin.get(API+"/staff/me").json()==[]


def test_concurrent_capacity_and_reschedule(admin, db_engine):
    from test_markets import draft, new_market, new_venue
    ids = [new_market(admin, draft(new_venue(admin)["venue_id"]))["market_id"] for _ in range(2)]
    with Session(db_engine) as db, db.begin():
        eq=Equipment(equipment_name="棚架",total_qty=1)
        db.add(eq)
        db.flush()
        eid=eq.equipment_id
    barrier=Barrier(2)
    def reserve(mid):
        with Session(db_engine) as db:
            barrier.wait(timeout=10)
            try:
                assign_equipment(mid,eid,Allocation(qty=1),db,None)
                return True
            except ApiError as e:
                assert e.code=="equipment_capacity"
                return False
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(reserve,ids))
    assert sorted(results)==[False,True]
    with Session(db_engine) as db, db.begin():
        winner=db.scalar(select(EventEquipment.market_id).where(EventEquipment.equipment_id==eid))
        loser=next(mid for mid in ids if mid!=winner)
        market=locked(db,MarketEvent,loser)
        winning=db.get(MarketEvent,winner)
        market.start_date=winning.end_date+timedelta(days=1)
        market.end_date=market.start_date
        db.add(EventEquipment(market_id=loser,equipment_id=eid,qty=1))
        db.flush()
        try:
            validate_equipment_dates(db,market,winning.end_date,winning.end_date)
        except ApiError as exc:
            assert exc.code=="equipment_capacity"
        else:
            raise AssertionError("shared boundary should conflict")
        validate_equipment_dates(db,market,market.start_date,market.end_date)
        winning.status="Cancelled"
        db.flush()
        validate_equipment_dates(db,market,winning.end_date,winning.end_date)

def test_reschedule_competes_with_allocation_and_total_reduction(admin, db_engine):
    from app.modules.markets.integrations import MarketIntegrations
    from app.modules.markets.schemas import MarketDraft
    from app.modules.markets.service import update_market
    from app.modules.operations.router import update_equipment
    from app.modules.operations.schemas import EquipmentInput
    from test_markets import draft, new_market, new_venue

    for reduce_total in (False, True):
        a = draft(new_venue(admin)["venue_id"], start_date="2100-02-10", end_date="2100-02-10")
        b = draft(new_venue(admin)["venue_id"], start_date="2100-02-11", end_date="2100-02-11")
        first = new_market(admin, a)["market_id"]
        second = new_market(admin, b)["market_id"]
        capacity = 2 if reduce_total else 1
        eid = admin.post(API+"/equipment", json={"equipment_name":"燈","total_qty":capacity}).json()["equipment_id"]
        assert admin.put(f"{API}/equipment/markets/{first}/{eid}", json={"qty":1}).status_code == 200
        if reduce_total:
            assert admin.put(f"{API}/equipment/markets/{second}/{eid}", json={"qty":1}).status_code == 200
        barrier = Barrier(2)

        def compete(move):
            with Session(db_engine) as db:
                barrier.wait(timeout=10)
                try:
                    if move:
                        proposed = MarketDraft(**{**a, "end_date":b["end_date"]})
                        update_market(db,first,proposed,MarketIntegrations(validate_equipment_dates=validate_equipment_dates))
                    elif reduce_total:
                        update_equipment(eid,EquipmentInput(equipment_name="燈",total_qty=1),db,None)
                    else:
                        assign_equipment(second,eid,Allocation(qty=1),db,None)
                    return True
                except ApiError as exc:
                    assert exc.code == "equipment_capacity"
                    return False
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(compete,[True,False]))
        assert sorted(results) == [False, True]
        with Session(db_engine) as db:
            end = db.get(MarketEvent, first).end_date.isoformat()
            assert end == (b["end_date"] if results[0] else a["end_date"])
            from sqlalchemy import text
            peak = db.scalar(text("""
                SELECT max(used) FROM (
                  SELECT day,sum(qty) AS used FROM event_equipment JOIN market_event USING(market_id)
                  CROSS JOIN LATERAL generate_series(start_date::timestamp,end_date::timestamp,interval '1 day') day
                  WHERE equipment_id=:eid AND status<>'Cancelled' GROUP BY day
                ) daily
            """), {"eid":eid})
            assert peak <= db.get(Equipment,eid).total_qty


def test_midnight_and_separate_aggregations(admin, db_engine):
    from datetime import datetime
    from uuid import uuid4
    from app.db.models import CustomerOrder, OrderItem, Product, EventSponsor, Sponsor
    from app.seed import TAIPEI
    with Session(db_engine) as db, db.begin():
        order = db.scalar(select(CustomerOrder))
        item = db.scalar(select(OrderItem))
        p = db.get(Product,item.product_id)
        second = Product(vendor_id=p.vendor_id,category_id=p.category_id,product_name="果乾",base_price=90)
        db.add(second)
        db.flush()
        db.add(OrderItem(order_id=order.order_id,product_id=second.product_id,qty=1,unit_price=30))
        day = db.scalar(select(MarketEvent.start_date).where(MarketEvent.status=="Finished"))
        market = db.scalar(select(MarketEvent.market_id).where(MarketEvent.status=="Finished"))
        order.order_time = datetime.combine(day,datetime.min.time(),TAIPEI)-timedelta(minutes=4)
        order.completed_time = order.order_time+timedelta(minutes=3)
        order.total_amount = 180
        for state in ("Completed","Pending","Cancelled"):
            when = order.order_time+timedelta(minutes=4)
            other = CustomerOrder(user_id=order.user_id,assignment_id=order.assignment_id,request_token=uuid4(),
                status=state,order_time=when,completed_time=when if state=="Completed" else None,
                cancelled_time=when if state=="Cancelled" else None,total_amount=15)
            db.add(other)
            db.flush()
            db.add(OrderItem(order_id=other.order_id,product_id=p.product_id,qty=1,unit_price=15))
        for amount in (50,75):
            sponsor=Sponsor(sponsor_name=str(amount))
            db.add(sponsor)
            db.flush()
            db.add(EventSponsor(market_id=market,sponsor_id=sponsor.sponsor_id,sponsor_amount=amount))
    path=f"{API}/analytics/markets/{market}/overview"
    full=admin.get(path).json()
    assert (full["orders"],full["vendors"],full["quantity"],float(full["revenue"]),float(full["sponsorship"]))==(2,1,4,195,125)
    after=admin.get(path,params={"start":day,"end":day}).json()
    assert (after["orders"],after["quantity"],float(after["revenue"]))==(1,1,15)
