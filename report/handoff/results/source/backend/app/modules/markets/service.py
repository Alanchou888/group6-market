from datetime import date, datetime

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app.core.config import TAIPEI
from app.core.enums import ActiveStatus, MarketStatus
from app.core.http import ApiError, Page, Paging
from app.modules.markets.integrations import MarketIntegrations, run_in_market_transaction
from app.modules.markets.models import EventSession, MarketEvent
from app.modules.markets.schemas import MarketDraft, MarketView, SessionDraft
from app.modules.operations.models import EventEquipment
from app.modules.orders.models import CustomerOrder, Inventory, OrderItem
from app.modules.vendor_booth.models import Booth, BoothAssignment
from app.modules.venues.models import Venue

NEXT_STATUS = {
    MarketStatus.PLANNING: MarketStatus.APPLYING,
    MarketStatus.APPLYING: MarketStatus.READY,
    MarketStatus.READY: MarketStatus.ONGOING,
    MarketStatus.ONGOING: MarketStatus.FINISHED,
}


def market_page(
    db: Session, page: Paging, *, internal: bool = False, q: str = "",
    venue_id: int | None = None, status: MarketStatus | None = None,
    date_from: date | None = None, date_to: date | None = None,
) -> Page[MarketView]:
    if date_from and date_to and date_from > date_to:
        raise ApiError(422, "invalid_date_range", "查詢起日不得晚於迄日。")
    query = select(MarketEvent).join(MarketEvent.venue).options(contains_eager(MarketEvent.venue))
    if not internal:
        query = query.where(MarketEvent.status != MarketStatus.PLANNING)
    if term := q.strip():
        query = query.where(or_(
            MarketEvent.market_name.icontains(term, autoescape=True),
            MarketEvent.description.icontains(term, autoescape=True),
            Venue.venue_name.icontains(term, autoescape=True),
            Venue.address.icontains(term, autoescape=True),
        ))
    if venue_id is not None:
        query = query.where(MarketEvent.venue_id == venue_id)
    if status is not None:
        query = query.where(MarketEvent.status == status)
    if date_from is not None:
        query = query.where(MarketEvent.end_date >= date_from)
    if date_to is not None:
        query = query.where(MarketEvent.start_date <= date_to)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(MarketEvent.start_date, MarketEvent.market_id).offset(page.offset).limit(page.page_size)
    ).all()
    return Page[MarketView](items=items, total=total, **page.model_dump())


def find_market(db: Session, market_id: int, *, internal: bool = False, lock: bool = False) -> MarketEvent:
    market = db.get(MarketEvent, market_id, with_for_update=lock or None, populate_existing=lock)
    if market is None or (not internal and market.status == MarketStatus.PLANNING):
        raise ApiError(404, "market_not_found", "找不到這場市集。")
    return market


def _locked_venue(db: Session, venue_id: int, previous: int | None) -> Venue:
    ids = {venue_id} if previous is None else {venue_id, previous}
    venues = db.scalars(
        select(Venue).where(Venue.venue_id.in_(ids)).order_by(Venue.venue_id).with_for_update()
        .execution_options(populate_existing=True)
    )
    venue = next((item for item in venues if item.venue_id == venue_id), None)
    if venue is None:
        raise ApiError(404, "venue_not_found", "找不到選擇的場地。")
    if venue_id != previous and venue.status != ActiveStatus.ACTIVE:
        raise ApiError(409, "inactive_venue", "選擇的場地已停用。")
    return venue


def _check_venue_dates(db: Session, payload: MarketDraft, market_id: int | None = None) -> None:
    query = select(MarketEvent.market_id).where(
        MarketEvent.venue_id == payload.venue_id,
        MarketEvent.status != MarketStatus.CANCELLED,
        MarketEvent.start_date <= payload.end_date,
        MarketEvent.end_date >= payload.start_date,
    )
    if market_id is not None:
        query = query.where(MarketEvent.market_id != market_id)
    if db.scalar(select(query.exists())):
        raise ApiError(409, "venue_date_overlap", "同一場地已有日期重疊的市集。")


def create_market(db: Session, payload: MarketDraft) -> MarketEvent:
    venue = _locked_venue(db, payload.venue_id, None)
    _check_venue_dates(db, payload)
    market = MarketEvent(**payload.model_dump(), status=MarketStatus.PLANNING, venue=venue)
    db.add(market)
    db.commit()
    return market


def schedule(db: Session, market_id: int, on_date: date | None = None) -> list[EventSession]:
    query = select(EventSession).where(EventSession.market_id == market_id)
    if on_date is not None:
        query = query.where(EventSession.session_date == on_date)
    return list(db.scalars(query.order_by(EventSession.session_date, EventSession.start_time, EventSession.session_id)))


def _check_session_date(draft: MarketDraft | MarketEvent, session: SessionDraft | EventSession) -> None:
    if not draft.start_date <= session.session_date <= draft.end_date:
        raise ApiError(422, "session_outside_market", "時段日期須落在活動期間。")
    if draft.application_end >= datetime.combine(session.session_date, session.start_time, TAIPEI):
        raise ApiError(422, "application_deadline", "申請截止須早於首個營業時段。")


def update_market(
    db: Session, market_id: int, payload: MarketDraft, integrations: MarketIntegrations
) -> MarketEvent:
    market = find_market(db, market_id, internal=True, lock=True)
    venue = _locked_venue(db, payload.venue_id, market.venue_id)
    if market.status != MarketStatus.CANCELLED:
        _check_venue_dates(db, payload, market_id)
    for session in schedule(db, market_id):
        _check_session_date(payload, session)
    dates_changed = (market.start_date, market.end_date) != (payload.start_date, payload.end_date)
    if dates_changed and market.status != MarketStatus.CANCELLED:
        if integrations.validate_equipment_dates is not None:
            run_in_market_transaction(db, integrations.validate_equipment_dates, market, payload.start_date, payload.end_date)
        elif db.scalar(select(exists().where(EventEquipment.market_id == market_id))):
            raise ApiError(409, "equipment_integration_required", "此市集已有器材配置，須完成器材衝突檢查後才能改期。")
    for key, value in payload.model_dump().items():
        setattr(market, key, value)
    market.venue = venue
    db.commit()
    return market


def _market_orders(market_id: int, *columns):
    return (
        select(*(columns or (CustomerOrder.order_id,))).select_from(CustomerOrder)
        .join(BoothAssignment, CustomerOrder.assignment_id == BoothAssignment.assignment_id)
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .where(Booth.market_id == market_id)
    )


def _cancel_orders(db: Session, market_id: int, integrations: MarketIntegrations) -> None:
    pending = select(_market_orders(market_id).where(CustomerOrder.status == "Pending").exists())
    if not db.scalar(pending):
        return
    if integrations.cancel_pending_orders is None:
        raise ApiError(409, "orders_integration_required", "此市集仍有待處理訂單，須先完成訂單取消及庫存回補。")

    lines = db.execute(
        _market_orders(
            market_id, CustomerOrder.order_id, CustomerOrder.assignment_id, OrderItem.product_id,
            OrderItem.qty, Inventory.stocked_qty, Inventory.remaining_qty,
        )
        .outerjoin(OrderItem, OrderItem.order_id == CustomerOrder.order_id)
        .outerjoin(Inventory, and_(
            Inventory.assignment_id == CustomerOrder.assignment_id,
            Inventory.product_id == OrderItem.product_id,
        ))
        .where(CustomerOrder.status == "Pending")
    )
    pending_ids = set()
    expected_inventory: dict[tuple[int, int], tuple[int, int]] = {}
    for order_id, assignment_id, product_id, qty, stocked, remaining in lines:
        if qty is None or remaining is None:
            raise ApiError(409, "order_inventory_inconsistent", "待處理訂單缺少明細或對應庫存。")
        pending_ids.add(order_id)
        key = (assignment_id, product_id)
        _, expected = expected_inventory.get(key, (stocked, remaining))
        expected_inventory[key] = (stocked, expected + qty)

    run_in_market_transaction(db, integrations.cancel_pending_orders, market_id)
    cancelled = set(db.scalars(_market_orders(market_id).where(CustomerOrder.status == "Cancelled")))
    if not pending_ids.issubset(cancelled) or db.scalar(pending):
        raise ApiError(409, "pending_orders_remain", "訂單取消程序尚有未處理的訂單。")
    inventory = db.execute(
        select(Inventory.assignment_id, Inventory.product_id, Inventory.stocked_qty, Inventory.remaining_qty)
        .join(BoothAssignment, Inventory.assignment_id == BoothAssignment.assignment_id)
        .join(Booth, BoothAssignment.booth_id == Booth.booth_id)
        .where(Booth.market_id == market_id)
    )
    actual_inventory = {(assignment_id, product_id): (stocked, remaining) for assignment_id, product_id, stocked, remaining in inventory}
    if any(actual_inventory.get(key) != expected for key, expected in expected_inventory.items()):
        raise ApiError(409, "inventory_restore_incomplete", "訂單取消的庫存回補量不符。")


def change_market_status(
    db: Session, market_id: int, new_status: MarketStatus, integrations: MarketIntegrations
) -> MarketEvent:
    market = find_market(db, market_id, internal=True, lock=True)
    if new_status == market.status:
        return market
    if market.status not in NEXT_STATUS or new_status not in {NEXT_STATUS[market.status], MarketStatus.CANCELLED}:
        raise ApiError(409, "invalid_market_transition", "這場市集無法從目前狀態切換到指定狀態。")
    if new_status == MarketStatus.CANCELLED:
        _cancel_orders(db, market_id, integrations)
    market.status = new_status
    db.commit()
    return market


def _find_session(db: Session, market_id: int, session_id: int) -> EventSession:
    session = db.get(EventSession, session_id)
    if session is None or session.market_id != market_id:
        raise ApiError(404, "session_not_found", "找不到這個營業時段。")
    return session


def _check_session_overlap(db: Session, market_id: int, draft: SessionDraft, existing: EventSession | None) -> None:
    query = select(EventSession.session_id).where(
        EventSession.market_id == market_id,
        EventSession.session_date == draft.session_date,
        EventSession.start_time < draft.end_time,
        EventSession.end_time > draft.start_time,
    )
    if existing is not None:
        query = query.where(EventSession.session_id != existing.session_id)
    if db.scalar(select(query.exists())):
        raise ApiError(409, "session_overlap", "此市集已有重疊的營業時段。")


def _protect_session_orders(db: Session, existing: EventSession, replacement: SessionDraft | None = None) -> None:
    original_start = datetime.combine(existing.session_date, existing.start_time, TAIPEI)
    original_end = datetime.combine(existing.session_date, existing.end_time, TAIPEI)
    orders_at_risk = _market_orders(existing.market_id).where(
        CustomerOrder.order_time >= original_start, CustomerOrder.order_time < original_end
    )
    if replacement is not None:
        new_start = datetime.combine(replacement.session_date, replacement.start_time, TAIPEI)
        new_end = datetime.combine(replacement.session_date, replacement.end_time, TAIPEI)
        orders_at_risk = orders_at_risk.where(
            or_(CustomerOrder.order_time < new_start, CustomerOrder.order_time >= new_end)
        )
    if db.scalar(select(orders_at_risk.exists())):
        raise ApiError(409, "session_has_orders", "這項變更會影響已有訂單的營業時段。")


def save_session(
    db: Session, market_id: int, draft: SessionDraft, session_id: int | None = None
) -> EventSession:
    market = find_market(db, market_id, internal=True, lock=True)
    existing = _find_session(db, market_id, session_id) if session_id is not None else None
    _check_session_date(market, draft)
    _check_session_overlap(db, market_id, draft, existing)
    if existing is not None:
        _protect_session_orders(db, existing, draft)
        for key, value in draft.model_dump().items():
            setattr(existing, key, value)
        session = existing
    else:
        session = EventSession(market_id=market_id, **draft.model_dump())
        db.add(session)
    db.commit()
    return session


def delete_session(db: Session, market_id: int, session_id: int) -> None:
    find_market(db, market_id, internal=True, lock=True)
    session = _find_session(db, market_id, session_id)
    _protect_session_orders(db, session)
    db.delete(session)
    db.commit()
