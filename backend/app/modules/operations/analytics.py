from datetime import date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends
from sqlalchemy import distinct, func, select

from app.core.enums import Role
from app.core.http import ApiError, EntityId, Paging, paging
from app.db.session import DB
from app.modules.accounts.models import AppUser
from app.modules.accounts.security import OrganizerUser, require_roles
from app.modules.markets.models import MarketEvent
from app.modules.orders.models import CustomerOrder, OrderItem
from app.modules.vendor_booth.models import Booth, BoothApplication, BoothAssignment, Product, VendorProfile
from .models import EventSponsor

router = APIRouter(prefix="/analytics")
VendorUser = Annotated[AppUser, Depends(require_roles(Role.VENDOR))]
TAIPEI = ZoneInfo("Asia/Taipei")


def sales_rows(start, end, market_id=None, owner=None, product_id=None):
    if start and end and start > end:
        raise ApiError(422, "date_range", "起日須早於或等於迄日。")
    stmt = (select(CustomerOrder.order_id, Booth.market_id, Product.vendor_id, Product.product_id,
                   Product.product_name, OrderItem.qty, (OrderItem.qty * OrderItem.unit_price).label("amount"))
            .select_from(OrderItem).join(CustomerOrder, CustomerOrder.order_id == OrderItem.order_id)
            .join(Product, Product.product_id == OrderItem.product_id)
            .join(BoothAssignment, BoothAssignment.assignment_id == CustomerOrder.assignment_id)
            .join(Booth, Booth.booth_id == BoothAssignment.booth_id)
            .where(CustomerOrder.status == "Completed"))
    if market_id is not None:
        stmt = stmt.where(Booth.market_id == market_id)
    if product_id is not None:
        stmt = stmt.where(Product.product_id == product_id)
    if owner is not None:
        stmt = stmt.join(VendorProfile, VendorProfile.vendor_id == Product.vendor_id).where(VendorProfile.user_id == owner)
    if start:
        stmt = stmt.where(CustomerOrder.completed_time >= datetime.combine(start, time.min, TAIPEI))
    if end and end < date.max:
        stmt = stmt.where(CustomerOrder.completed_time < datetime.combine(end + timedelta(days=1), time.min, TAIPEI))
    return stmt.subquery()


def sales_summary(db, rows):
    return dict(db.execute(select(func.count(distinct(rows.c.order_id)).label("orders"),
                                  func.count(distinct(rows.c.vendor_id)).label("vendors"),
                                  func.coalesce(func.sum(rows.c.qty), 0).label("quantity"),
                                  func.coalesce(func.sum(rows.c.amount), 0).label("revenue"))).mappings().one())


def ranking(rows):
    qty = func.sum(rows.c.qty)
    return select(rows.c.product_id, rows.c.product_name, qty.label("quantity"),
                  func.sum(rows.c.amount).label("revenue")).group_by(
        rows.c.product_id, rows.c.product_name).order_by(qty.desc(), rows.c.product_id)


@router.get("/markets/{market_id}/overview")
def overview(market_id: EntityId, db: DB, user: OrganizerUser, start: date | None = None, end: date | None = None):
    if db.get(MarketEvent, market_id) is None:
        raise ApiError(404, "market_missing", "找不到市集。")
    rows = sales_rows(start, end, market_id)
    applications = db.execute(select(BoothApplication.status, func.count()).where(
        BoothApplication.market_id == market_id).group_by(BoothApplication.status)).all()
    booths = db.scalar(select(func.count(Booth.booth_id)).where(Booth.market_id == market_id))
    assigned = db.scalar(select(func.count(distinct(BoothAssignment.booth_id))).join(Booth).where(
        Booth.market_id == market_id, BoothAssignment.status == "Active"))
    sponsorship = db.scalar(select(func.coalesce(func.sum(EventSponsor.sponsor_amount), 0))
                            .where(EventSponsor.market_id == market_id))
    return dict(**sales_summary(db, rows), applications=dict(applications), booths=booths, assigned=assigned,
                assignment_rate=assigned / booths if booths else 0, sponsorship=sponsorship,
                products=db.execute(ranking(rows)).mappings().all())


@router.get("/vendors/me/sales")
def vendor_sales(db: DB, user: VendorUser, options: Annotated[Paging, Depends(paging)],
                 market_id: int | None = None, product_id: int | None = None,
                 start: date | None = None, end: date | None = None):
    rows = sales_rows(start, end, market_id, user.user_id, product_id)
    products = ranking(rows)
    total = db.scalar(select(func.count()).select_from(products.order_by(None).subquery()))
    return dict(**sales_summary(db, rows), total=total, **options.model_dump(),
                items=db.execute(products.offset(options.offset).limit(options.page_size)).mappings().all())
