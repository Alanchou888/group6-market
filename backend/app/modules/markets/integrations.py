from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.http import ApiError
from app.modules.markets.models import MarketEvent


@dataclass(frozen=True)
class MarketIntegrations:
    """Callbacks work in A's transaction and must leave commit/rollback to A."""

    cancel_pending_orders: Callable[[Session, int], None] | None = None
    validate_equipment_dates: Callable[[Session, MarketEvent, date, date], None] | None = None


def run_in_market_transaction(db: Session, callback: Callable, *args) -> None:
    transaction = db.get_transaction()
    invalid_boundary = ApiError(409, "integration_transaction_boundary", "整合程序須由市集交易統一提交。")

    def reject_commit(session: Session) -> None:
        raise invalid_boundary

    event.listen(db, "before_commit", reject_commit)
    try:
        callback(db, *args)
        if db.get_transaction() is not transaction or not db.is_active:
            raise invalid_boundary
        db.flush()
    finally:
        event.remove(db, "before_commit", reject_commit)
