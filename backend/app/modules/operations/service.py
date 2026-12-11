from collections import defaultdict
from datetime import date

from sqlalchemy import select

from app.core.http import ApiError
from app.modules.markets.models import MarketEvent
from .models import Equipment, EventEquipment


def locked(db, model, key):
    row = db.get(model, key, with_for_update=True, populate_existing=True)
    if row is None:
        raise ApiError(404, "resource_missing", "找不到指定資料。")
    return row


def editable_market(db, market_id):
    market = locked(db, MarketEvent, market_id)
    if market.status in {"Finished", "Cancelled"}:
        raise ApiError(409, "market_closed", "已結束或取消的市集僅供查詢。")
    return market


def check_capacity(db, equipment, total, replacement=None):
    query = select(MarketEvent.start_date, MarketEvent.end_date, EventEquipment.qty).join(
        EventEquipment, EventEquipment.market_id == MarketEvent.market_id
    ).where(EventEquipment.equipment_id == equipment.equipment_id, MarketEvent.status != "Cancelled")
    if replacement:
        market_id, start, end, qty = replacement
        query = query.where(MarketEvent.market_id != market_id,
                            MarketEvent.start_date <= end, MarketEvent.end_date >= start)
    intervals = list(db.execute(query))
    if replacement:
        intervals.append((start, end, qty))
    changes = defaultdict(int)
    for first, last, quantity in intervals:
        changes[first.toordinal()] += quantity
        changes[last.toordinal() + 1] -= quantity
    used = 0
    for day, change in sorted(changes.items()):
        used += change
        if used > total:
            raise ApiError(409, "equipment_capacity", f"{equipment.equipment_name} 於 {date.fromordinal(day)} 需要 {used} 件，可調度 {total} 件。")


def validate_equipment_dates(db, market, new_start, new_end):
    reservations = db.execute(select(EventEquipment.equipment_id, EventEquipment.qty)
                              .where(EventEquipment.market_id == market.market_id)
                              .order_by(EventEquipment.equipment_id)).all()
    for equipment_id, qty in reservations:
        equipment = locked(db, Equipment, equipment_id)
        check_capacity(db, equipment, equipment.total_qty, (market.market_id, new_start, new_end, qty))
