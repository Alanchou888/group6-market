"""Development fixtures and first Organizer setup."""

import argparse
from datetime import datetime, time, timedelta
from decimal import Decimal
from getpass import getpass
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import TAIPEI
from app.core.enums import Role
from app.db.models import (
    AppUser, Booth, BoothApplication, BoothAssignment, CustomerOrder, EventSession, EventSponsor,
    Inventory, MarketEvent, OrderItem, Product, ProductCategory, Sponsor, StaffAssignment, UserRole, VendorProfile, Venue,
)
from app.db.session import make_engine, make_session_factory
from app.modules.accounts.schemas import SignUp
from app.modules.accounts.security import passwords

DEMO_PASSWORD = "MarketDemo!2026"
DEMO_ORDER_TOKEN = UUID("98087d03-f898-5d62-95f0-458f912f7d8f")


def record(db: Session, model, identity: dict, **values):
    item = db.scalar(select(model).filter_by(**identity))
    if item is None:
        item = model(**identity, **values)
        db.add(item)
        db.flush()
    return item


def account(db: Session, name: str, email: str, password: str, roles: tuple[Role, ...]) -> AppUser:
    user = db.scalar(select(AppUser).where(AppUser.email == email))
    if user is None:
        user = AppUser(
            email=email, user_name=name, password_hash=passwords.hash(password),
            role_assignments=[UserRole(role=role) for role in roles],
        )
        db.add(user)
        db.flush()
    return user


def seed_demo(db: Session) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(1490373121)"))
    if db.scalar(select(CustomerOrder.order_id).where(CustomerOrder.request_token == DEMO_ORDER_TOKEN).limit(1)) is not None:
        return
    today = datetime.now(TAIPEI).date()
    saturday = today + timedelta(days=(5 - today.weekday()) % 7 or 7)
    customer = account(db, "逛集會員", "customer@example.com", DEMO_PASSWORD, (Role.CUSTOMER,))
    vendor_user = account(db, "拾葉小農", "vendor@example.com", DEMO_PASSWORD, (Role.VENDOR,))
    staff = account(db, "市集工作人員", "staff@example.com", DEMO_PASSWORD, (Role.STAFF,))
    account(db, "市集主辦人", "organizer@example.com", DEMO_PASSWORD, (Role.ORGANIZER,))
    account(db, "多角色試用帳號", "multi@example.com", DEMO_PASSWORD, (Role.CUSTOMER, Role.VENDOR, Role.STAFF, Role.ORGANIZER))

    expo = record(db, Venue, {"venue_name": "花博公園圓山廣場"}, postal_code="104", address="臺北市中山區玉門街 1 號")
    songshan = record(db, Venue, {"venue_name": "松山文創園區"}, postal_code="110", address="臺北市信義區光復南路 133 號")
    gongguan = record(db, Venue, {"venue_name": "公館水源廣場"}, postal_code="100", address="臺北市中正區羅斯福路四段 92 號")
    demo_markets = [
        ("圓山週末農夫市集", expo, saturday, 2, "Ready", "從當季蔬果、米食與果醬認識生產者，歡迎帶著購物袋來逛。"),
        ("松菸手作生活集", songshan, saturday + timedelta(days=14), 2, "Applying", "陶器、纖維手作和小型出版相聚在松菸。歡迎風格獨立的創作者報名。"),
        ("公館河岸小市集", gongguan, today, 1, "Ongoing", "順路到廣場喝杯咖啡，選一件二手小物。"),
        ("小農秋收交換會", expo, today - timedelta(days=21), 1, "Finished", "小農帶來當季農產，分享保存與料理方式。"),
        ("冬日二手交換會", gongguan, saturday + timedelta(days=21), 1, "Cancelled", "本場活動已取消。"),
        ("松菸新年手作集", songshan, saturday + timedelta(days=28), 1, "Planning", "正在籌備的新年市集。"),
    ]
    markets = {}
    for name, venue, start, days, status, description in demo_markets:
        market = record(db, MarketEvent, {"market_name": name}, venue_id=venue.venue_id,
                        start_date=start, end_date=start + timedelta(days=days - 1),
                        application_start=datetime.combine(start - timedelta(days=25), time(9), TAIPEI),
                        application_end=datetime.combine(start - timedelta(days=1), time(18), TAIPEI),
                        status=status, description=description)
        markets[status] = market
        for index in range((market.end_date - market.start_date).days + 1):
            record(
                db, EventSession,
                {"market_id": market.market_id, "session_date": market.start_date + timedelta(days=index), "start_time": time(10)},
                end_time=time(17),
            )

    past = markets["Finished"]
    vendor = record(db, VendorProfile, {"user_id": vendor_user.user_id}, brand_name="拾葉小農", phone="0900000000")
    category = record(db, ProductCategory, {"category_name": "農產"})
    product = record(db, Product, {"vendor_id": vendor.vendor_id, "product_name": "紅心芭樂"},
                     category_id=category.category_id, base_price=Decimal("75.00"))
    booth = record(db, Booth, {"market_id": past.market_id, "booth_no": "A01"}, area="長廊區", rental_fee=Decimal("450.00"))
    application = record(db, BoothApplication, {"vendor_id": vendor.vendor_id, "market_id": past.market_id},
                         apply_time=past.application_start + timedelta(hours=1), status="Approved")
    assignment = record(db, BoothAssignment, {"application_id": application.application_id, "booth_id": booth.booth_id},
                        assigned_time=past.application_end + timedelta(hours=1))
    record(db, Inventory, {"assignment_id": assignment.assignment_id, "product_id": product.product_id},
           stocked_qty=20, remaining_qty=18, selling_price=Decimal("75.00"))
    order_time = datetime.combine(past.start_date, time(10, 15), TAIPEI)
    order = record(db, CustomerOrder, {"user_id": customer.user_id, "request_token": DEMO_ORDER_TOKEN},
                   assignment_id=assignment.assignment_id, order_time=order_time,
                   completed_time=order_time + timedelta(minutes=4), total_amount=Decimal("150.00"), status="Completed")
    record(db, OrderItem, {"order_id": order.order_id, "product_id": product.product_id}, qty=2, unit_price=Decimal("75.00"))
    sponsor = record(db, Sponsor, {"sponsor_name": "社區示範協會"})
    record(db, EventSponsor, {"market_id": past.market_id, "sponsor_id": sponsor.sponsor_id}, sponsor_content="攤位指引立牌")
    record(db, StaffAssignment, {"market_id": past.market_id, "user_id": staff.user_id}, duty="入口引導")


def bootstrap_organizer(db: Session) -> None:
    payload = SignUp(
        user_name=input("姓名 "),
        email=input("電子郵件 "),
        password=getpass("新密碼（至少 10 個字元） "),
    )
    db.execute(text("SELECT pg_advisory_xact_lock(1490373120)"))
    if db.scalar(select(UserRole.user_id).where(UserRole.role == Role.ORGANIZER).limit(1)) is not None:
        raise SystemExit("已有主辦人員，請從共用後台管理其他帳號。")
    user = account(db, payload.user_name, payload.email, payload.password, (Role.ORGANIZER,))
    if Role.ORGANIZER not in user.roles:
        raise SystemExit("這個電子郵件已有帳號，請用未註冊的電子郵件建立首位主辦人員。")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--organizer", action="store_true", help="Interactively set up the first Organizer")
    args = parser.parse_args()
    engine = make_engine()
    factory = make_session_factory(engine)
    try:
        with factory.begin() as db:
            if args.organizer:
                bootstrap_organizer(db)
            else:
                seed_demo(db)
        print("主辦人員已建立。" if args.organizer else "開發資料已就緒。")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
