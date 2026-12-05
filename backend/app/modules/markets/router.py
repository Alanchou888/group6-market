from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.enums import MarketStatus, Role
from app.core.http import MAX_BIGINT, EntityId, Page, Paging, paging
from app.db.session import DB
from app.modules.accounts.security import OptionalUser, OrganizerUser, check_roles
from app.modules.markets import service
from app.modules.markets.schemas import MarketDetail, MarketDraft, MarketState, MarketView, SessionDraft, SessionView

router = APIRouter(prefix="/markets", tags=["markets"])


@router.get("", response_model=Page[MarketView])
def list_markets(
    db: DB, user: OptionalUser, page: Annotated[Paging, Depends(paging)],
    internal: bool = False, q: Annotated[str, Query(max_length=100)] = "",
    venue_id: Annotated[int | None, Query(ge=1, le=MAX_BIGINT)] = None, status: MarketStatus | None = None,
    date_from: date | None = None, date_to: date | None = None,
):
    if internal:
        check_roles(user, Role.ORGANIZER)
    return service.market_page(
        db, page, internal=internal, q=q, venue_id=venue_id, status=status, date_from=date_from, date_to=date_to
    )


@router.post("", response_model=MarketView, status_code=status.HTTP_201_CREATED)
def add_market(payload: MarketDraft, db: DB, organizer: OrganizerUser):
    return service.create_market(db, payload)


@router.get("/{market_id}", response_model=MarketDetail)
def read_market(market_id: EntityId, db: DB, user: OptionalUser, internal: bool = False):
    if internal:
        check_roles(user, Role.ORGANIZER)
    market = MarketView.model_validate(service.find_market(db, market_id, internal=internal))
    sessions = service.schedule(db, market_id)
    return MarketDetail(**market.model_dump(), sessions=[SessionView.model_validate(item) for item in sessions])


@router.put("/{market_id}", response_model=MarketView)
def edit_market(market_id: EntityId, payload: MarketDraft, request: Request, db: DB, organizer: OrganizerUser):
    return service.update_market(db, market_id, payload, request.app.state.market_integrations)


@router.patch("/{market_id}/status", response_model=MarketView)
def edit_market_status(market_id: EntityId, payload: MarketState, request: Request, db: DB, organizer: OrganizerUser):
    return service.change_market_status(db, market_id, payload.status, request.app.state.market_integrations)


@router.get("/{market_id}/sessions", response_model=list[SessionView])
def list_sessions(market_id: EntityId, db: DB, user: OptionalUser, internal: bool = False, on_date: date | None = None):
    if internal:
        check_roles(user, Role.ORGANIZER)
    service.find_market(db, market_id, internal=internal)
    return service.schedule(db, market_id, on_date)


@router.post("/{market_id}/sessions", response_model=SessionView, status_code=status.HTTP_201_CREATED)
def add_session(market_id: EntityId, payload: SessionDraft, db: DB, organizer: OrganizerUser):
    return service.save_session(db, market_id, payload)


@router.put("/{market_id}/sessions/{session_id}", response_model=SessionView)
def edit_session(market_id: EntityId, session_id: EntityId, payload: SessionDraft, db: DB, organizer: OrganizerUser):
    return service.save_session(db, market_id, payload, session_id)


@router.delete("/{market_id}/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_session(market_id: EntityId, session_id: EntityId, db: DB, organizer: OrganizerUser):
    service.delete_session(db, market_id, session_id)
