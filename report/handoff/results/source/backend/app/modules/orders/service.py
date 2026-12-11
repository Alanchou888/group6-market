"""Inventory, orders, pickup and cancellation for module C.

Lock order, shared with modules A and B (docs/module-handoff.md):
market FOR SHARE -> booth_assignment FOR SHARE (by assignment_id) -> customer_order FOR UPDATE
(by order_id) -> inventory FOR UPDATE (by assignment_id, product_id).
Every status and quantity check is repeated after the locks are held, against the database
clock read at that moment rather than the transaction start time.
"""

import logging
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import TAIPEI
from app.core.enums import ActiveStatus, MarketStatus, Role
from app.core.http import ApiError, Page, Paging
from app.modules.accounts.models import AppUser
from app.modules.accounts.security import check_roles, require_owner
from app.modules.markets.models import EventSession, MarketEvent
from app.modules.orders.models import CustomerOrder, Inventory, OrderItem
from app.modules.orders.schemas import (
    AssignmentOption, BrandOption, CategoryOption, InventoryDraft, InventoryFacets, InventoryOptions,
    InventoryStatus, ManagedInventory, OrderDraft, OrderItemView, OrderScope, OrderStatus, OrderView,
    OrderWindow, ProductOption, PublicInventory,
)
from app.modules.vendor_booth.models import (
    Booth, BoothApplication, BoothAssignment, Product, ProductCategory, VendorProfile,
)

log = logging.getLogger(__name__)

PICKUP_WINDOW = timedelta(minutes=10)
MAX_TOTAL = Decimal("9999999999.99")  # numeric(12,2)
MAX_INT = 2_147_483_647
CLOSED_MARKETS = {MarketStatus.FINISHED, MarketStatus.CANCELLED}
TOKEN_CONSTRAINT = "uq_customer_order_user_id_request_token"


def current_time(db: Session) -> datetime:
    """Database wall clock at this statement (not the transaction start)."""
    return db.scalar(select(func.clock_timestamp()))


# --- Ownership context and locks -------------------------------------------------------------


@dataclass(frozen=True)
class AssignmentContext:
    assignment_id: int
    booth_id: int
    market_id: int
    vendor_id: int
    vendor_user_id: int


def _context_query() -> Select:
    return (
        select(
            BoothAssignment.assignment_id, BoothAssignment.booth_id, Booth.market_id,
            BoothApplication.vendor_id, VendorProfile.user_id,
        )
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .join(BoothApplication, BoothAssignment.application_id == BoothApplication.application_id)
        .join(VendorProfile, BoothApplication.vendor_id == VendorProfile.vendor_id)
    )


def assignment_context(db: Session, assignment_id: int) -> AssignmentContext:
    row = db.execute(_context_query().where(BoothAssignment.assignment_id == assignment_id)).one_or_none()
    if row is None:
        raise ApiError(404, "assignment_not_found", "找不到這個攤位分配。")
    return AssignmentContext(*row)


def _lock_market(db: Session, market_id: int) -> MarketEvent:
    return db.scalars(
        select(MarketEvent).where(MarketEvent.market_id == market_id)
        .with_for_update(read=True).execution_options(populate_existing=True)
    ).one()


def _lock_assignments(db: Session, assignment_ids: Iterable[int]) -> dict[int, BoothAssignment]:
    rows = db.scalars(
        select(BoothAssignment).where(BoothAssignment.assignment_id.in_(sorted(set(assignment_ids))))
        .order_by(BoothAssignment.assignment_id)
        .with_for_update(read=True).execution_options(populate_existing=True)
    )
    return {row.assignment_id: row for row in rows}


def _lock_order(db: Session, order_id: int) -> CustomerOrder:
    return db.scalars(
        select(CustomerOrder).where(CustomerOrder.order_id == order_id)
        .with_for_update().execution_options(populate_existing=True)
    ).one()


def _lock_inventory(db: Session, keys: Iterable[tuple[int, int]]) -> dict[tuple[int, int], Inventory]:
    keys = sorted(set(keys))
    if not keys:
        return {}
    rows = db.scalars(
        select(Inventory)
        .where(or_(*(and_(Inventory.assignment_id == a, Inventory.product_id == p) for a, p in keys)))
        .order_by(Inventory.assignment_id, Inventory.product_id)
        .with_for_update().execution_options(populate_existing=True)
    )
    return {(row.assignment_id, row.product_id): row for row in rows}


# --- Sale window -----------------------------------------------------------------------------


def order_window(db: Session, market: MarketEvent, now: datetime) -> OrderWindow:
    """Open while the market is Ongoing and Taipei time is in [start, end) of a session."""
    if market.status in CLOSED_MARKETS:
        return OrderWindow.CLOSED
    local = now.astimezone(TAIPEI)
    day, clock = local.date(), local.time()
    sessions = select(EventSession.session_id).where(EventSession.market_id == market.market_id)
    if market.status == MarketStatus.ONGOING and db.scalar(select(sessions.where(
        EventSession.session_date == day, EventSession.start_time <= clock, EventSession.end_time > clock,
    ).exists())):
        return OrderWindow.OPEN
    if db.scalar(select(sessions.where(or_(
        EventSession.session_date > day,
        and_(EventSession.session_date == day, EventSession.start_time > clock),
    )).exists())):
        return OrderWindow.UPCOMING
    return OrderWindow.CLOSED


def _require_open(db: Session, market: MarketEvent, now: datetime) -> None:
    if market.status != MarketStatus.ONGOING:
        raise ApiError(409, "market_not_open", "這場市集目前沒有開放預訂。")
    if order_window(db, market, now) != OrderWindow.OPEN:
        raise ApiError(409, "outside_session", "現在不在營業時段內，營業開始後才能預訂。")


def _require_sellable_booth(db: Session, assignment: BoothAssignment | None, context: AssignmentContext) -> None:
    if assignment is None or assignment.status != ActiveStatus.ACTIVE:
        raise ApiError(409, "assignment_inactive", "這個攤位分配已取消，無法販售。")
    if db.scalar(select(Booth.status).where(Booth.booth_id == context.booth_id)) != "Open":
        raise ApiError(409, "booth_closed", "這個攤位已關閉。")
    if db.scalar(select(VendorProfile.status).where(VendorProfile.vendor_id == context.vendor_id)) != ActiveStatus.ACTIVE:
        raise ApiError(409, "vendor_inactive", "這個攤商目前停止營業。")


# --- Public catalogue ------------------------------------------------------------------------


def _visible_inventory() -> Select:
    return (
        select(
            Inventory.assignment_id, Inventory.product_id, Product.product_name, Product.description,
            Product.category_id, ProductCategory.category_name, VendorProfile.vendor_id, VendorProfile.brand_name,
            Booth.booth_no, MarketEvent.market_id, MarketEvent.market_name, Inventory.selling_price,
            Inventory.remaining_qty,
        )
        .join(Product, Inventory.product_id == Product.product_id)
        .join(ProductCategory, Product.category_id == ProductCategory.category_id)
        .join(BoothAssignment, Inventory.assignment_id == BoothAssignment.assignment_id)
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .join(MarketEvent, Booth.market_id == MarketEvent.market_id)
        .join(BoothApplication, BoothAssignment.application_id == BoothApplication.application_id)
        .join(VendorProfile, BoothApplication.vendor_id == VendorProfile.vendor_id)
        .where(
            MarketEvent.status != MarketStatus.PLANNING,
            BoothAssignment.status == ActiveStatus.ACTIVE,
            Booth.status == "Open",
            VendorProfile.status == ActiveStatus.ACTIVE,
            Product.status == ActiveStatus.ACTIVE,
            Product.vendor_id == VendorProfile.vendor_id,
            Inventory.status == InventoryStatus.ON_SALE,
        )
    )


def browse_inventory(
    db: Session, page: Paging, *, market_id: int | None = None, vendor_id: int | None = None,
    category_id: int | None = None, min_price: Decimal | None = None, max_price: Decimal | None = None,
    q: str = "",
) -> Page[PublicInventory]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ApiError(422, "invalid_price_range", "最低價不得高於最高價。")
    query = _visible_inventory()
    if market_id is not None:
        query = query.where(MarketEvent.market_id == market_id)
    if vendor_id is not None:
        query = query.where(VendorProfile.vendor_id == vendor_id)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if min_price is not None:
        query = query.where(Inventory.selling_price >= min_price)
    if max_price is not None:
        query = query.where(Inventory.selling_price <= max_price)
    if term := q.strip():
        query = query.where(or_(
            Product.product_name.icontains(term, autoescape=True),
            Product.description.icontains(term, autoescape=True),
            VendorProfile.brand_name.icontains(term, autoescape=True),
        ))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(MarketEvent.market_id, Booth.booth_no, Product.product_name, Product.product_id)
        .offset(page.offset).limit(page.page_size)
    ).mappings().all()
    now = current_time(db)
    windows = {
        market.market_id: order_window(db, market, now)
        for market in db.scalars(select(MarketEvent).where(MarketEvent.market_id.in_({row["market_id"] for row in rows})))
    }
    items = [PublicInventory(**row, order_window=windows[row["market_id"]]) for row in rows]
    return Page[PublicInventory](items=items, total=total, **page.model_dump())


def inventory_facets(db: Session, market_id: int | None) -> InventoryFacets:
    window = None
    visible = _visible_inventory()
    if market_id is not None:
        market = db.get(MarketEvent, market_id)
        if market is None or market.status == MarketStatus.PLANNING:
            raise ApiError(404, "market_not_found", "找不到這場市集。")
        window = order_window(db, market, current_time(db))
        visible = visible.where(MarketEvent.market_id == market_id)
    visible = visible.subquery()
    brands = db.execute(
        select(visible.c.vendor_id, visible.c.brand_name).distinct().order_by(visible.c.brand_name, visible.c.vendor_id)
    ).mappings()
    categories = db.execute(
        select(visible.c.category_id, visible.c.category_name).distinct()
        .order_by(visible.c.category_name, visible.c.category_id)
    ).mappings()
    return InventoryFacets(
        brands=[BrandOption(**row) for row in brands],
        categories=[CategoryOption(**row) for row in categories],
        order_window=window,
    )


# --- Vendor inventory management -------------------------------------------------------------


def _ordered_qty(status: OrderStatus):
    return (
        select(func.coalesce(func.sum(OrderItem.qty), 0))
        .join(CustomerOrder, OrderItem.order_id == CustomerOrder.order_id)
        .where(
            CustomerOrder.assignment_id == Inventory.assignment_id,
            OrderItem.product_id == Inventory.product_id,
            CustomerOrder.status == status,
        )
        .scalar_subquery()
    )


def _managed_inventory(user_id: int) -> Select:
    return (
        select(
            Inventory.assignment_id, Inventory.product_id, Product.product_name,
            Product.status.label("product_status"), MarketEvent.market_id, MarketEvent.market_name,
            MarketEvent.status.label("market_status"), Booth.booth_no,
            BoothAssignment.status.label("assignment_status"), Inventory.stocked_qty, Inventory.remaining_qty,
            _ordered_qty(OrderStatus.PENDING).label("pending_qty"),
            _ordered_qty(OrderStatus.COMPLETED).label("completed_qty"),
            Inventory.selling_price, Inventory.status,
        )
        .join(Product, Inventory.product_id == Product.product_id)
        .join(BoothAssignment, Inventory.assignment_id == BoothAssignment.assignment_id)
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .join(MarketEvent, Booth.market_id == MarketEvent.market_id)
        .join(BoothApplication, BoothAssignment.application_id == BoothApplication.application_id)
        .join(VendorProfile, BoothApplication.vendor_id == VendorProfile.vendor_id)
        .where(VendorProfile.user_id == user_id)
    )


def managed_inventory_page(
    db: Session, user: AppUser, page: Paging, *, assignment_id: int | None = None,
    status: InventoryStatus | None = None,
) -> Page[ManagedInventory]:
    query = _managed_inventory(user.user_id)
    if assignment_id is not None:
        query = query.where(Inventory.assignment_id == assignment_id)
    if status is not None:
        query = query.where(Inventory.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(MarketEvent.start_date.desc(), Inventory.assignment_id.desc(), Product.product_name, Inventory.product_id)
        .offset(page.offset).limit(page.page_size)
    ).mappings()
    return Page[ManagedInventory](items=[ManagedInventory(**row) for row in rows], total=total, **page.model_dump())


def _managed_row(db: Session, user_id: int, assignment_id: int, product_id: int) -> ManagedInventory:
    row = db.execute(_managed_inventory(user_id).where(
        Inventory.assignment_id == assignment_id, Inventory.product_id == product_id,
    )).mappings().one()
    return ManagedInventory(**row)


def inventory_options(db: Session, user: AppUser) -> InventoryOptions:
    vendor = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user.user_id))
    if vendor is None:
        return InventoryOptions(brand_name=None, assignments=[], products=[])
    assignments = db.execute(
        select(
            BoothAssignment.assignment_id, MarketEvent.market_id, MarketEvent.market_name,
            MarketEvent.status.label("market_status"), MarketEvent.start_date, MarketEvent.end_date, Booth.booth_no,
        )
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .join(MarketEvent, Booth.market_id == MarketEvent.market_id)
        .join(BoothApplication, BoothAssignment.application_id == BoothApplication.application_id)
        .where(
            BoothApplication.vendor_id == vendor.vendor_id,
            BoothAssignment.status == ActiveStatus.ACTIVE,
            MarketEvent.status.not_in(CLOSED_MARKETS),
        )
        .order_by(MarketEvent.start_date, BoothAssignment.assignment_id)
    ).mappings()
    products = db.execute(
        select(Product.product_id, Product.product_name, ProductCategory.category_name, Product.base_price)
        .join(ProductCategory, Product.category_id == ProductCategory.category_id)
        .where(Product.vendor_id == vendor.vendor_id, Product.status == ActiveStatus.ACTIVE)
        .order_by(Product.product_name, Product.product_id)
    ).mappings()
    return InventoryOptions(
        brand_name=vendor.brand_name,
        assignments=[AssignmentOption(**row) for row in assignments],
        products=[ProductOption(**row) for row in products],
    )


def _vendor_assignment(db: Session, user: AppUser, assignment_id: int) -> tuple[AssignmentContext, MarketEvent, BoothAssignment]:
    context = assignment_context(db, assignment_id)
    require_owner(user, context.vendor_user_id)
    market = _lock_market(db, context.market_id)
    assignment = _lock_assignments(db, [assignment_id]).get(assignment_id)
    if market.status in CLOSED_MARKETS:
        raise ApiError(409, "market_closed", "這場市集已結束或取消，無法調整庫存。")
    _require_sellable_booth(db, assignment, context)
    return context, market, assignment


def save_inventory(
    db: Session, user: AppUser, assignment_id: int, product_id: int, draft: InventoryDraft,
) -> tuple[ManagedInventory, bool]:
    context, _, _ = _vendor_assignment(db, user, assignment_id)
    product = db.get(Product, product_id)
    if product is None:
        raise ApiError(404, "product_not_found", "找不到這項商品。")
    if product.vendor_id != context.vendor_id:
        raise ApiError(403, "product_not_owned", "只能上架自己品牌的商品。")
    item = _lock_inventory(db, [(assignment_id, product_id)]).get((assignment_id, product_id))
    if draft.status == InventoryStatus.ON_SALE and product.status != ActiveStatus.ACTIVE:
        raise ApiError(409, "product_inactive", "商品已停用，無法上架販售。")
    created = item is None
    if created:
        if draft.stocked_qty is None:
            raise ApiError(422, "stocked_qty_required", "第一次上架請填寫備貨量。")
        item = Inventory(
            assignment_id=assignment_id, product_id=product_id, stocked_qty=draft.stocked_qty,
            remaining_qty=draft.stocked_qty, selling_price=draft.selling_price, status=draft.status,
        )
        db.add(item)
    else:
        if draft.stocked_qty is not None and draft.stocked_qty != item.stocked_qty:
            raise ApiError(409, "use_restock", "既有庫存請用補貨增加數量，不能直接改寫備貨量。")
        item.selling_price = draft.selling_price
        item.status = draft.status
    db.flush()
    view = _managed_row(db, user.user_id, assignment_id, product_id)
    db.commit()
    return view, created


def restock_inventory(db: Session, user: AppUser, assignment_id: int, product_id: int, qty: int) -> ManagedInventory:
    _vendor_assignment(db, user, assignment_id)
    item = _lock_inventory(db, [(assignment_id, product_id)]).get((assignment_id, product_id))
    if item is None:
        raise ApiError(404, "inventory_not_found", "這項商品尚未在此攤位上架。")
    if item.stocked_qty + qty > MAX_INT:
        raise ApiError(409, "restock_overflow", "補貨後的數量超過系統上限。")
    item.stocked_qty += qty
    item.remaining_qty += qty
    db.flush()
    view = _managed_row(db, user.user_id, assignment_id, product_id)
    db.commit()
    return view


# --- Orders ----------------------------------------------------------------------------------


def _order_by_token(db: Session, user_id: int, draft: OrderDraft) -> CustomerOrder | None:
    return db.scalar(
        select(CustomerOrder).where(CustomerOrder.user_id == user_id, CustomerOrder.request_token == draft.request_token)
        .execution_options(populate_existing=True)
    )


def _replay(db: Session, order: CustomerOrder, draft: OrderDraft) -> CustomerOrder:
    lines = dict(db.execute(select(OrderItem.product_id, OrderItem.qty).where(OrderItem.order_id == order.order_id)).tuples().all())
    if order.assignment_id != draft.assignment_id or lines != draft.quantities():
        raise ApiError(409, "request_token_reused", "這個預訂代碼已用於另一筆內容不同的訂單，請重新整理後再送出。")
    return order


def place_order(db: Session, user: AppUser, draft: OrderDraft) -> tuple[CustomerOrder, bool]:
    """Returns (order, created). A replay of the same token and content returns the original order."""
    user_id = user.user_id
    if (existing := _order_by_token(db, user_id, draft)) is not None:
        return _replay(db, existing, draft), False
    wanted = draft.quantities()
    context = assignment_context(db, draft.assignment_id)
    market = _lock_market(db, context.market_id)
    assignment = _lock_assignments(db, [context.assignment_id]).get(context.assignment_id)
    stock = _lock_inventory(db, [(context.assignment_id, product_id) for product_id in wanted])
    # A concurrent request with this token may have committed while we waited for the locks.
    if (existing := _order_by_token(db, user_id, draft)) is not None:
        db.rollback()
        return _replay(db, _order_by_token(db, user_id, draft), draft), False
    now = current_time(db)
    _require_open(db, market, now)
    _require_sellable_booth(db, assignment, context)

    order = CustomerOrder(
        user_id=user_id, assignment_id=context.assignment_id, order_time=now, status=OrderStatus.PENDING,
        total_amount=Decimal("0"), request_token=draft.request_token,
    )
    db.add(order)
    try:
        db.flush()
    except IntegrityError as error:
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) != TOKEN_CONSTRAINT:
            raise
        db.rollback()
        return _replay(db, _order_by_token(db, user_id, draft), draft), False

    products = {row.product_id: row for row in db.scalars(select(Product).where(Product.product_id.in_(wanted)))}
    total = Decimal("0")
    for product_id in sorted(wanted):
        qty = wanted[product_id]
        product = products.get(product_id)
        item = stock.get((context.assignment_id, product_id))
        if product is None:
            raise ApiError(404, "product_not_found", "找不到選擇的商品。")
        if (
            product.vendor_id != context.vendor_id or product.status != ActiveStatus.ACTIVE
            or item is None or item.status != InventoryStatus.ON_SALE
        ):
            raise ApiError(409, "product_unavailable", f"「{product.product_name}」目前沒有在這個攤位販售。")
        if item.remaining_qty < qty:
            raise ApiError(409, "insufficient_stock", f"「{product.product_name}」庫存不足，目前剩 {item.remaining_qty} 件。")
        item.remaining_qty -= qty
        db.add(OrderItem(order_id=order.order_id, product_id=product_id, unit_price=item.selling_price, qty=qty))
        total += item.selling_price * qty
    if total > MAX_TOTAL:
        raise ApiError(422, "order_total_too_large", "訂單總額超過上限，請分批預訂。")
    order.total_amount = total
    db.commit()
    return order, True


def _cancel_locked(db: Session, orders: list[CustomerOrder], now: datetime) -> None:
    """Cancel locked Pending orders and return their quantities to stock exactly once."""
    pending = [order for order in orders if order.status == OrderStatus.PENDING]
    if not pending:
        return
    assignment_of = {order.order_id: order.assignment_id for order in pending}
    returned: dict[tuple[int, int], int] = defaultdict(int)
    for order_id, product_id, qty in db.execute(
        select(OrderItem.order_id, OrderItem.product_id, OrderItem.qty).where(OrderItem.order_id.in_(assignment_of))
    ):
        returned[(assignment_of[order_id], product_id)] += qty
    stock = _lock_inventory(db, returned)
    for key, qty in returned.items():
        item = stock.get(key)
        if item is None or item.remaining_qty + qty > item.stocked_qty:
            raise ApiError(409, "order_inventory_inconsistent", "訂單明細與庫存不一致，無法回補。")
        item.remaining_qty += qty
    for order in pending:
        order.status = OrderStatus.CANCELLED
        order.cancelled_time = now
    db.flush()


@dataclass(frozen=True)
class OrderContext:
    order_id: int
    user_id: int
    assignment: AssignmentContext


def _order_context(db: Session, order_id: int) -> OrderContext:
    row = db.execute(
        select(CustomerOrder.order_id, CustomerOrder.user_id, CustomerOrder.assignment_id).where(CustomerOrder.order_id == order_id)
    ).one_or_none()
    if row is None:
        raise ApiError(404, "order_not_found", "找不到這筆訂單。")
    return OrderContext(row.order_id, row.user_id, assignment_context(db, row.assignment_id))


def _authorize(user: AppUser, context: OrderContext, scope: OrderScope) -> None:
    if scope == OrderScope.CUSTOMER:
        check_roles(user, Role.CUSTOMER)
        require_owner(user, context.user_id)
    else:
        check_roles(user, Role.VENDOR)
        require_owner(user, context.assignment.vendor_user_id)


def _lock_for_order(db: Session, context: OrderContext) -> CustomerOrder:
    _lock_market(db, context.assignment.market_id)
    _lock_assignments(db, [context.assignment.assignment_id])
    return _lock_order(db, context.order_id)


def complete_order(db: Session, user: AppUser, order_id: int) -> CustomerOrder:
    context = _order_context(db, order_id)
    _authorize(user, context, OrderScope.VENDOR)
    order = _lock_for_order(db, context)
    if order.status == OrderStatus.COMPLETED:
        db.rollback()
        return order
    if order.status == OrderStatus.CANCELLED:
        raise ApiError(409, "order_cancelled", "這筆訂單已取消，不能確認取貨。")
    now = current_time(db)
    if now > order.order_time + PICKUP_WINDOW:
        _cancel_locked(db, [order], now)
        db.commit()
        raise ApiError(409, "order_expired", "已超過 10 分鐘取貨期限，訂單已取消並回補庫存。")
    order.status = OrderStatus.COMPLETED
    order.completed_time = now
    db.commit()
    return order


def cancel_order(db: Session, user: AppUser, order_id: int, scope: OrderScope) -> CustomerOrder:
    context = _order_context(db, order_id)
    _authorize(user, context, scope)
    order = _lock_for_order(db, context)
    if order.status == OrderStatus.CANCELLED:
        db.rollback()
        return order
    if order.status == OrderStatus.COMPLETED:
        raise ApiError(409, "order_completed", "這筆訂單已完成取貨，不能取消。")
    _cancel_locked(db, [order], current_time(db))
    db.commit()
    return order


# --- Cross-module callbacks (caller owns commit/rollback) ------------------------------------


def cancel_pending_assignment_orders(db: Session, assignment_id: int) -> int:
    """For module B: the caller already holds the market and assignment locks."""
    _lock_assignments(db, [assignment_id])
    orders = list(db.scalars(
        select(CustomerOrder)
        .where(CustomerOrder.assignment_id == assignment_id, CustomerOrder.status == OrderStatus.PENDING)
        .order_by(CustomerOrder.order_id)
        .with_for_update().execution_options(populate_existing=True)
    ))
    _cancel_locked(db, orders, current_time(db))
    return len(orders)


def cancel_pending_market_orders(db: Session, market_id: int) -> None:
    """For module A's MarketIntegrations.cancel_pending_orders; A holds the market FOR UPDATE."""
    assignment_ids = db.scalars(
        select(BoothAssignment.assignment_id).join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .where(Booth.market_id == market_id).order_by(BoothAssignment.assignment_id)
    ).all()
    for assignment_id in assignment_ids:
        cancel_pending_assignment_orders(db, assignment_id)


# --- Pickup deadline expiry ------------------------------------------------------------------


def expire_overdue_orders(session_factory: sessionmaker) -> int:
    """Cancel Pending orders past the pickup deadline, one transaction per assignment."""
    with session_factory() as db:
        now = current_time(db)
        targets = db.execute(
            select(Booth.market_id, CustomerOrder.assignment_id).distinct()
            .join(BoothAssignment, CustomerOrder.assignment_id == BoothAssignment.assignment_id)
            .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
            .where(CustomerOrder.status == OrderStatus.PENDING, CustomerOrder.order_time < now - PICKUP_WINDOW)
            .order_by(Booth.market_id, CustomerOrder.assignment_id)
        ).all()
    expired = 0
    for market_id, assignment_id in targets:
        with session_factory() as db:
            try:
                _lock_market(db, market_id)
                _lock_assignments(db, [assignment_id])
                now = current_time(db)
                orders = list(db.scalars(
                    select(CustomerOrder).where(
                        CustomerOrder.assignment_id == assignment_id, CustomerOrder.status == OrderStatus.PENDING,
                        CustomerOrder.order_time < now - PICKUP_WINDOW,
                    ).order_by(CustomerOrder.order_id).with_for_update().execution_options(populate_existing=True)
                ))
                _cancel_locked(db, orders, now)
                db.commit()
                expired += len(orders)
            except ApiError as error:
                db.rollback()
                log.error("Order expiry skipped assignment %s: %s", assignment_id, error.code)
    return expired


# --- Order queries ---------------------------------------------------------------------------


def _order_rows() -> Select:
    return (
        select(
            CustomerOrder, MarketEvent.market_id, MarketEvent.market_name, Booth.booth_no,
            VendorProfile.brand_name, AppUser.user_name.label("customer_name"),
        )
        .join(BoothAssignment, CustomerOrder.assignment_id == BoothAssignment.assignment_id)
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .join(MarketEvent, Booth.market_id == MarketEvent.market_id)
        .join(BoothApplication, BoothAssignment.application_id == BoothApplication.application_id)
        .join(VendorProfile, BoothApplication.vendor_id == VendorProfile.vendor_id)
        .join(AppUser, CustomerOrder.user_id == AppUser.user_id)
    )


def _scoped(query: Select, user: AppUser, scope: OrderScope) -> Select:
    if scope == OrderScope.CUSTOMER:
        check_roles(user, Role.CUSTOMER)
        return query.where(CustomerOrder.user_id == user.user_id)
    check_roles(user, Role.VENDOR)
    return query.where(VendorProfile.user_id == user.user_id)


def _views(db: Session, rows) -> list[OrderView]:
    rows = list(rows)
    items: dict[int, list[OrderItemView]] = defaultdict(list)
    if rows:
        for order_id, product_id, name, price, qty in db.execute(
            select(OrderItem.order_id, OrderItem.product_id, Product.product_name, OrderItem.unit_price, OrderItem.qty)
            .join(Product, OrderItem.product_id == Product.product_id)
            .where(OrderItem.order_id.in_([row[0].order_id for row in rows]))
            .order_by(OrderItem.order_id, Product.product_name, OrderItem.product_id)
        ):
            items[order_id].append(OrderItemView(
                product_id=product_id, product_name=name, unit_price=price, qty=qty, subtotal=price * qty,
            ))
    now = current_time(db)
    views = []
    for order, market_id, market_name, booth_no, brand_name, customer_name in rows:
        deadline = order.order_time + PICKUP_WINDOW
        views.append(OrderView(
            order_id=order.order_id, status=order.status, order_time=order.order_time, pickup_deadline=deadline,
            is_overdue=order.status == OrderStatus.PENDING and now > deadline,
            completed_time=order.completed_time, cancelled_time=order.cancelled_time,
            total_amount=order.total_amount, request_token=order.request_token,
            assignment_id=order.assignment_id, market_id=market_id, market_name=market_name, booth_no=booth_no,
            brand_name=brand_name, customer_name=customer_name, items=items[order.order_id],
        ))
    return views


def order_page(
    db: Session, user: AppUser, scope: OrderScope, page: Paging, *, status: OrderStatus | None = None,
    assignment_id: int | None = None,
) -> Page[OrderView]:
    query = _scoped(_order_rows(), user, scope)
    if status is not None:
        query = query.where(CustomerOrder.status == status)
    if assignment_id is not None:
        query = query.where(CustomerOrder.assignment_id == assignment_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(CustomerOrder.order_time.desc(), CustomerOrder.order_id.desc()).offset(page.offset).limit(page.page_size)
    ).all()
    return Page[OrderView](items=_views(db, rows), total=total, **page.model_dump())


def order_view(db: Session, order_id: int) -> OrderView:
    row = db.execute(_order_rows().where(CustomerOrder.order_id == order_id).execution_options(populate_existing=True)).one()
    return _views(db, [row])[0]


def read_order(db: Session, user: AppUser, order_id: int, scope: OrderScope) -> OrderView:
    _authorize(user, _order_context(db, order_id), scope)
    return order_view(db, order_id)
