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
    AppUser,
    UserRole,
    Venue,
    MarketEvent,
    EventSession,
    VendorProfile,
    ProductCategory,
    Product,
    Booth,
    BoothApplication,
    BoothAssignment,
    Inventory,
    CustomerOrder,
    OrderItem,
    Equipment,
    EventEquipment,
    Sponsor,
    EventSponsor,
    StaffAssignment,
)
from app.db.session import make_engine
from app.modules.behavior.store import BehaviorStore
from app.modules.accounts.security import passwords
from app.seed import DEMO_PASSWORD, seed_demo

PROFILES = {
    "small": (8, 40, 400, 3000),
    "full": (104, 300, 5000, 100000),
    "benchmark": (104, 300, 5000, 100000),
}
DATASET = "history-v2"
START = datetime(2026, 9, 1, tzinfo=TAIPEI)
END = datetime(2026, 12, 1, tzinfo=TAIPEI)
VENUES = [
    ("花博公園長廊廣場", "臺北市中山區玉門街1號", "圓山好食週末市集"),
    ("松山文創園區", "臺北市信義區光復南路133號", "松菸手作生活集"),
    ("華山1914文化創意產業園區", "臺北市中正區八德路一段1號", "華山日常選物集"),
    ("希望廣場", "臺北市中正區北平東路31號", "北平東路好物集"),
]
CATALOG = [
    (
        "當季蔬果",
        [
            "珍珠芭樂",
            "紅心芭樂",
            "小番茄",
            "有機青菜",
            "栗子南瓜",
            "香甜地瓜",
            "鮮採菇包",
            "新鮮玉米",
            "當季柑橘",
            "手摘檸檬",
        ],
        50,
        130,
    ),
    (
        "手作飲品",
        [
            "手沖咖啡",
            "冷萃咖啡",
            "檸檬紅茶",
            "桂花烏龍",
            "鮮奶茶",
            "蜂蜜柚子茶",
            "黑糖豆乳",
            "洛神花茶",
            "香草拿鐵",
            "季節果汁",
        ],
        55,
        120,
    ),
    (
        "日常烘焙",
        [
            "原味司康",
            "可可司康",
            "肉桂捲",
            "鹽可頌",
            "全麥麵包",
            "檸檬磅蛋糕",
            "抹茶餅乾",
            "堅果塔",
            "奶油吐司",
            "莓果瑪芬",
        ],
        50,
        140,
    ),
    (
        "生活陶器",
        [
            "手捏茶杯",
            "小花器",
            "釉彩飯碗",
            "點心盤",
            "陶製香座",
            "咖啡濾杯",
            "手作小碟",
            "陶土湯匙",
            "雙耳杯",
            "長形陶盤",
        ],
        180,
        650,
    ),
    (
        "織物小物",
        [
            "棉麻提袋",
            "植物染方巾",
            "手織杯墊",
            "拼布收納袋",
            "帆布筆袋",
            "編織髮帶",
            "刺繡胸針",
            "布書衣",
            "棉線零錢包",
            "日常餐墊",
        ],
        180,
        480,
    ),
]


def add_rows(db, model, rows, key):
    return list(
        db.scalars(insert(model).returning(key, sort_by_parameter_order=True), rows)
    )


def generate(db, profile):
    nm, nv, nb, target = PROFILES[profile]
    if db.scalar(
        select(MarketEvent.market_id).where(
            MarketEvent.description.like("%[history-v2]%")
        )
    ):
        raise ValueError("history-v2 already exists. Use a new isolated database.")
    seed_demo(db)
    rng = random.Random(60061211)
    password_hash = passwords.hash(DEMO_PASSWORD)
    users = add_rows(
        db,
        AppUser,
        [
            dict(
                user_name=f"課程合成會員{i + 1}",
                email=f"history-v2-{i}@example.test",
                password_hash=password_hash,
            )
            for i in range(nb + nv + 80)
        ],
        AppUser.user_id,
    )
    buyers, vendor_users, staff = users[:nb], users[nb : nb + nv], users[nb + nv :]
    db.execute(
        insert(UserRole),
        [dict(user_id=u, role="Customer") for u in buyers + vendor_users]
        + [dict(user_id=u, role="Vendor") for u in vendor_users]
        + [dict(user_id=u, role="Staff") for u in staff],
    )
    prefixes = [
        "山間",
        "日和",
        "青木",
        "小島",
        "拾光",
        "木子",
        "慢慢",
        "南風",
        "初夏",
        "一隅",
        "田邊",
        "暖日",
        "白露",
        "和光",
        "森野",
        "晨光",
        "午後",
        "溪畔",
        "好日",
        "晴川",
    ]
    middles = [
        "小院",
        "日常",
        "工房",
        "小屋",
        "手記",
        "生活",
        "散步",
        "手作",
        "選物",
        "作坊",
        "小舖",
        "之間",
        "集物",
        "小徑",
        "故事",
    ]
    vendors = add_rows(
        db,
        VendorProfile,
        [
            dict(
                user_id=u,
                brand_name=prefixes[i // 15] + middles[i % 15],
                phone="0900000000",
                description="課程合成品牌，非真實攤商",
            )
            for i, u in enumerate(vendor_users)
        ],
        VendorProfile.vendor_id,
    )
    cats = add_rows(
        db,
        ProductCategory,
        [dict(category_name=c[0]) for c in CATALOG],
        ProductCategory.category_id,
    )
    products = {}
    for v in vendors:
        c = rng.choices(range(5), [0.30, 0.25, 0.20, 0.15, 0.10])[0]
        _, names, low, high = CATALOG[c]
        factor = rng.uniform(0.85, 1.25)
        rows = [
            dict(
                vendor_id=v,
                category_id=cats[c],
                product_name=n,
                base_price=Decimal(round(rng.randint(low, high) * factor / 5) * 5),
                description="課程合成商品",
            )
            for n in names
        ]
        ids = add_rows(db, Product, rows, Product.product_id)
        products[v] = [(p, r["base_price"], c) for p, r in zip(ids, rows)]
    venues = add_rows(
        db, Venue, [dict(venue_name=n, address=a) for n, a, _ in VENUES], Venue.venue_id
    )
    sponsors = add_rows(
        db,
        Sponsor,
        [
            dict(
                sponsor_name=prefixes[i % 20] + ["生活合作社", "地方文化協會"][i // 20],
                contact_name="課程合成聯絡人",
                email=f"sponsor-{i}@example.test",
            )
            for i in range(24)
        ],
        Sponsor.sponsor_id,
    )
    eqnames = [
        "折疊桌",
        "活動椅",
        "遮陽棚",
        "延長線",
        "照明燈",
        "垃圾分類桶",
        "指示牌",
        "無線電",
        "急救箱",
        "推車",
        "飲水桶",
        "滅火器",
    ]
    equipment = add_rows(
        db,
        Equipment,
        [
            dict(equipment_name=n, total_qty=160 if i < 5 else 40)
            for i, n in enumerate(eqnames)
        ],
        Equipment.equipment_id,
    )
    # Bounded customer budgets retain occasional buyers and a frequent-customer tail.
    tickets = []
    for i, u in enumerate(buyers):
        budget = (
            rng.randint(1, 3)
            if i % 5 == 0
            else min(72, max(5, int(rng.lognormvariate(3.45, 0.48))))
        )
        tickets.extend([u] * budget)
    rng.shuffle(tickets)
    if len(tickets) < target:
        raise ValueError("Insufficient bounded customer budget")
    daily = Counter()
    weights = [
        rng.lognormvariate(0, 0.24)
        * [1.18, 1, 0.90, 1.1][m % 4]
        * (1.08 if (m // 4) % 2 == 0 else 0.95)
        for m in range(nm)
    ]
    quotas = [int(target * w / sum(weights)) for w in weights]
    for i in range(target - sum(quotas)):
        quotas[i % nm] += 1
    for m in range(nm):
        day = date(2026, 9, 5) + timedelta(weeks=m // 8, days=(m // 4) % 2)
        opening = datetime.combine(day, time(10), TAIPEI)
        market = MarketEvent(
            venue_id=venues[m % 4],
            market_name=f"{VENUES[m % 4][2]}｜{day:%m月%d日}",
            description="[history-v2] 課程合成歷史營運場次。場地名稱與地址採公開來源，活動日期、攤商及交易皆為合成。",
            start_date=day,
            end_date=day,
            application_start=opening - timedelta(days=30),
            application_end=opening - timedelta(days=1),
            status="Finished",
        )
        db.add(market)
        db.flush()
        db.add(
            EventSession(
                market_id=market.market_id,
                session_date=day,
                start_time=time(10),
                end_time=time(18),
            )
        )
        for j, u in enumerate(staff[(m % 4) * 6 : (m % 4) * 6 + 6]):
            db.add(
                StaffAssignment(
                    market_id=market.market_id,
                    user_id=u,
                    duty=[
                        "場地巡檢",
                        "服務台",
                        "攤商協調",
                        "環境維護",
                        "器材支援",
                        "秩序維護",
                    ][j],
                )
            )
        for sp in rng.sample(sponsors, rng.randint(2, 4)):
            db.add(
                EventSponsor(
                    market_id=market.market_id,
                    sponsor_id=sp,
                    sponsor_amount=rng.choice([2000, 3000, 5000, 8000]),
                    sponsor_content="課程合成地方活動支持",
                )
            )
        capacity = rng.choice([20, 24, 28, 32])
        occupied = int(capacity * rng.uniform(0.72, 0.92))
        for i, e in enumerate(equipment):
            db.add(
                EventEquipment(
                    market_id=market.market_id,
                    equipment_id=e,
                    qty=occupied if i < 5 else rng.randint(2, 6),
                )
            )
        active_vendors = rng.sample(vendors, occupied)
        allocations = []
        for n in range(capacity):
            booth = Booth(
                market_id=market.market_id,
                booth_no=f"{chr(65 + n // 10)}{n % 10 + 1:02}",
                rental_fee=rng.choice([350, 500, 650]),
                area="主走道" if n < 10 else "生活選物區",
            )
            db.add(booth)
            db.flush()
            if n >= occupied:
                continue
            vendor = active_vendors[n]
            ap = BoothApplication(
                market_id=market.market_id,
                vendor_id=vendor,
                status="Approved",
                apply_time=opening - timedelta(days=10),
            )
            db.add(ap)
            db.flush()
            assignment = BoothAssignment(
                booth_id=booth.booth_id,
                application_id=ap.application_id,
                assigned_time=opening - timedelta(hours=18),
            )
            db.add(assignment)
            db.flush()
            allocations.append((assignment, vendor))
        boothweights = [rng.lognormvariate(0, 0.75) for _ in allocations]
        boothweights[-1] = 0  # occupied but no sales, explicit denominator test case
        counts = Counter(
            rng.choices(range(len(allocations)), boothweights, k=quotas[m])
        )
        for n, (assignment, vendor) in enumerate(allocations):
            orders = []
            lines = []
            sold = Counter()
            for i in range(counts[n]):
                # Lunch peak, smaller afternoon peak. Bound pickup/cancel clocks within operating hours.
                minute = int(
                    rng.triangular(0, 460, 145 if rng.random() < 0.72 else 350)
                )
                when = opening + timedelta(minutes=minute, seconds=rng.randrange(60))
                completed = rng.random() > (0.08 if minute < 300 else 0.17)
                detail = [
                    (p, price, rng.choices([1, 2, 3], [0.80, 0.18, 0.02])[0])
                    for p, price, _ in rng.sample(
                        products[vendor], rng.choices([1, 2, 3], [0.2, 0.6, 0.2])[0]
                    )
                ]
                deferred = []
                buyer = tickets.pop()
                while daily[(buyer, day)] >= 6:
                    deferred.append(buyer)
                    buyer = tickets.pop()
                tickets[0:0] = deferred
                daily[(buyer, day)] += 1
                orders.append(
                    dict(
                        user_id=buyer,
                        assignment_id=assignment.assignment_id,
                        request_token=uuid5(
                            NAMESPACE_URL, f"{DATASET}/{profile}/{m}/{n}/{i}"
                        ),
                        order_time=when,
                        total_amount=sum(price * qty for _, price, qty in detail),
                        status="Completed" if completed else "Cancelled",
                        completed_time=when + timedelta(minutes=rng.randint(1, 8))
                        if completed
                        else None,
                        cancelled_time=None
                        if completed
                        else when + timedelta(minutes=10),
                    )
                )
                lines.append(detail)
                if completed:
                    sold.update({p: qty for p, _, qty in detail})
            if orders:
                ids = list(
                    db.scalars(
                        insert(CustomerOrder).returning(
                            CustomerOrder.order_id, sort_by_parameter_order=True
                        ),
                        orders,
                        execution_options={"render_nulls": True},
                    )
                )
                db.execute(
                    insert(OrderItem),
                    [
                        dict(order_id=oid, product_id=p, unit_price=price, qty=qty)
                        for oid, detail in zip(ids, lines)
                        for p, price, qty in detail
                    ],
                )
            db.execute(
                insert(Inventory),
                [
                    dict(
                        assignment_id=assignment.assignment_id,
                        product_id=p,
                        selling_price=price,
                        stocked_qty=sold[p] + 20,
                        remaining_qty=20,
                    )
                    for p, price, _ in products[vendor]
                ],
            )
            # A historical allocation may have sold before being retired. Analytics must retain its revenue.
            if n == 0:
                assignment.status = "Cancelled"


def generate_behavior(engine, profile):
    store = BehaviorStore(timeout_ms=60000)
    store.initialize()
    if store.collection is None:
        raise ValueError("MONGO_HOST required")
    rng = random.Random(60061212)
    with engine.connect() as db:
        rows = [
            dict(r)
            for r in db.execute(
                text(
                    "SELECT o.*,b.market_id,x.vendor_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth_application x USING(application_id) JOIN booth b USING(booth_id) JOIN market_event m ON m.market_id=b.market_id WHERE m.description LIKE '%[history-v2]%' ORDER BY o.order_id"
                )
            ).mappings()
        ]
        products = {
            r.order_id: r.products
            for r in db.execute(
                text(
                    "SELECT order_id,array_agg(product_id ORDER BY product_id) AS products FROM order_item GROUP BY order_id"
                )
            ).mappings()
        }
        catalog = {
            r.market_id: r.names
            for r in db.execute(
                text(
                    "SELECT b.market_id,array_agg(p.product_name) names FROM inventory i JOIN product p USING(product_id) JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) GROUP BY b.market_id"
                )
            ).mappings()
        }
    from pymongo import UpdateOne

    batch = []
    index = 0

    def emit(action, when, row, **fields):
        nonlocal index
        document = dict(
            event_id=(
                f"{action}:{row['order_id']}"
                if action in ("place_order", "complete_order")
                else str(uuid5(NAMESPACE_URL, f"{DATASET}:{index}"))
            ),
            action=action,
            timestamp=when.astimezone(timezone.utc),
            session_id=(
                f"user:{row['user_id']}"
                if action in ("place_order", "complete_order")
                else str(
                    uuid5(
                        NAMESPACE_URL, f"history-session:{row['user_id']}:{when.date()}"
                    )
                )
            ),
            user_id=(
                row["user_id"]
                if action in ("place_order", "complete_order") or rng.random() > 0.25
                else None
            ),
            dataset=DATASET,
            synthetic=True,
            **fields,
        )
        index += 1
        batch.append(
            UpdateOne(
                {"event_id": document["event_id"]},
                {"$setOnInsert": document},
                upsert=True,
            )
        )
        if len(batch) >= 1000:
            store.collection.bulk_write(batch, ordered=False)
            batch.clear()

    for r in rows:
        context = dict(order_id=r["order_id"], assignment_id=r["assignment_id"])
        emit("place_order", r["order_time"] + timedelta(milliseconds=100), r, **context)
        if r["status"] == "Completed":
            emit(
                "complete_order",
                r["completed_time"] + timedelta(milliseconds=100),
                r,
                **context,
            )
    target = 350000 if profile != "small" else 11000
    while index < target:
        r = rng.choice(rows)
        when = r["order_time"] - timedelta(seconds=rng.randint(5, 1800))
        action = rng.choices(
            [
                "view_product",
                "view_market",
                "view_vendor",
                "search_product",
                "search_market",
            ],
            [6, 2, 1, 3, 1],
        )[0]
        if action == "view_product":
            emit(
                action,
                when,
                r,
                product_id=rng.choice(products[r["order_id"]]),
                market_id=r["market_id"],
                vendor_id=r["vendor_id"],
            )
        elif action == "view_market":
            emit(action, when, r, market_id=r["market_id"])
        elif action == "view_vendor":
            emit(action, when, r, vendor_id=r["vendor_id"])
        elif action == "search_product":
            keyword = rng.choices(
                ["咖啡", "芭樂", "司康", "陶", "棉", "無麩質", "無糖果醬"],
                [5, 4, 3, 2, 2, 2, 1],
            )[0]
            emit(
                action,
                when,
                r,
                keyword=keyword,
                result_count=sum(keyword in n for n in catalog[r["market_id"]]),
                market_id=r["market_id"],
                filters={},
            )
        else:
            keyword = rng.choices(
                ["圓山", "松菸", "華山", "北平", "夜市"], [4, 3, 3, 2, 1]
            )[0]
            emit(
                action,
                when,
                r,
                keyword=keyword,
                result_count=0 if keyword == "夜市" else PROFILES[profile][0] // 4,
                filters={},
            )
    if batch:
        store.collection.bulk_write(batch, ordered=False)
    store.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--confirm-database", required=True)
    parser.add_argument("--behavior-only", action="store_true")
    args = parser.parse_args()
    engine = make_engine()
    if (
        args.confirm_database != engine.url.database
        or not args.confirm_database.endswith(("_demo", "_test", "_benchmark"))
    ):
        parser.error("Explicitly confirm a *_demo, *_test or *_benchmark database")
    if not args.behavior_only:
        with Session(engine) as db, db.begin():
            generate(db, args.profile)
    generate_behavior(engine, args.profile)
    engine.dispose()
    print(json.dumps({"profile": args.profile, "status": "generated"}))


if __name__ == "__main__":
    main()
