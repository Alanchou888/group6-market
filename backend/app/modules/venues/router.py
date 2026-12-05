from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import ActiveStatus
from app.core.http import ApiError, EntityId, Page, Paging, paging
from app.db.session import DB
from app.modules.accounts.security import OrganizerUser
from app.modules.markets.schemas import MarketView
from app.modules.markets.service import market_page
from app.modules.venues.models import Venue
from app.modules.venues.schemas import VenueDraft, VenueOption, VenueStatus, VenueView

router = APIRouter(prefix="/venues", tags=["venues"])


def require_venue(db: Session, venue_id: int, *, lock: bool = False) -> Venue:
    venue = db.get(Venue, venue_id, with_for_update=lock or None, populate_existing=lock)
    if venue is None:
        raise ApiError(404, "venue_not_found", "找不到這個場地。")
    return venue


@router.get("/directory", response_model=list[VenueOption])
def directory(db: DB):
    return list(db.scalars(select(Venue).where(Venue.status == ActiveStatus.ACTIVE).order_by(Venue.venue_name, Venue.venue_id)))


@router.get("", response_model=Page[VenueView])
def list_venues(
    db: DB, organizer: OrganizerUser, page: Annotated[Paging, Depends(paging)],
    q: Annotated[str, Query(max_length=100)] = "", status: ActiveStatus | None = None,
):
    query = select(Venue)
    if term := q.strip():
        query = query.where(or_(
            Venue.venue_name.icontains(term, autoescape=True), Venue.address.icontains(term, autoescape=True)
        ))
    if status is not None:
        query = query.where(Venue.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.order_by(Venue.venue_name, Venue.venue_id).offset(page.offset).limit(page.page_size)).all()
    return Page[VenueView](items=items, total=total, **page.model_dump())


@router.post("", response_model=VenueView, status_code=status.HTTP_201_CREATED)
def create_venue(payload: VenueDraft, db: DB, organizer: OrganizerUser):
    venue = Venue(**payload.model_dump(), status=ActiveStatus.ACTIVE)
    db.add(venue)
    db.commit()
    return venue


@router.get("/{venue_id}", response_model=VenueView)
def get_venue(venue_id: EntityId, db: DB, organizer: OrganizerUser):
    return require_venue(db, venue_id)


@router.put("/{venue_id}", response_model=VenueView)
def edit_venue(venue_id: EntityId, payload: VenueDraft, db: DB, organizer: OrganizerUser):
    venue = require_venue(db, venue_id, lock=True)
    for key, value in payload.model_dump().items():
        setattr(venue, key, value)
    db.commit()
    return venue


@router.patch("/{venue_id}/status", response_model=VenueView)
def set_venue_status(venue_id: EntityId, payload: VenueStatus, db: DB, organizer: OrganizerUser):
    venue = require_venue(db, venue_id, lock=True)
    venue.status = payload.status
    db.commit()
    return venue


@router.get("/{venue_id}/markets", response_model=Page[MarketView])
def venue_markets(venue_id: EntityId, db: DB, organizer: OrganizerUser, page: Annotated[Paging, Depends(paging)]):
    require_venue(db, venue_id)
    return market_page(db, page, venue_id=venue_id, internal=True)
