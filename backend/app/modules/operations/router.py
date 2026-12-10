from typing import Annotated
from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from app.core.enums import Role
from app.core.http import ApiError, EntityId, Paging, paging
from app.db.session import DB
from app.modules.accounts.models import AppUser, UserRole
from app.modules.accounts.security import OrganizerUser, require_roles
from app.modules.markets.models import EventSession, MarketEvent
from .models import Equipment, EventEquipment, EventSponsor, Sponsor, StaffAssignment
from .schemas import Allocation, Contribution, Duty, EquipmentInput, SponsorInput, Status
from .service import check_capacity, editable_market, locked
from .analytics import router as analytics

router = APIRouter(tags=["operations"])
router.include_router(analytics)
Pagination = Annotated[Paging, Depends(paging)]
StaffUser = Annotated[AppUser, Depends(require_roles(Role.STAFF, Role.ORGANIZER))]


def page(db, stmt, options):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = db.scalars(stmt.offset(options.offset).limit(options.page_size)).all()
    return dict(items=items, total=total, **options.model_dump())


def save(db, row, values):
    for key, value in values.model_dump().items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    return row


def market_exists(db, market_id):
    if db.get(MarketEvent, market_id) is None:
        raise ApiError(404, "market_missing", "找不到市集。")


def remove(db, model, key):
    db.delete(locked(db, model, key))
    db.commit()
    return Response(status_code=204)


@router.get("/sponsors")
def list_sponsors(db: DB, user: OrganizerUser, options: Pagination):
    return page(db, select(Sponsor).order_by(Sponsor.sponsor_id), options)


@router.post("/sponsors", status_code=201)
def create_sponsors(body: SponsorInput, db: DB, user: OrganizerUser):
    return save(db, Sponsor(), body)


@router.put("/sponsors/{sponsor_id}")
def update_sponsors(sponsor_id: EntityId, body: SponsorInput, db: DB, user: OrganizerUser):
    row = locked(db, Sponsor, sponsor_id)
    return save(db, row, body)


@router.patch("/sponsors/{sponsor_id}/status")
def status_sponsors(sponsor_id: EntityId, body: Status, db: DB, user: OrganizerUser):
    return save(db, locked(db, Sponsor, sponsor_id), body)


@router.get("/sponsors/markets/{market_id}")
def market_sponsors(market_id: EntityId, db: DB, user: OrganizerUser):
    market_exists(db, market_id)
    return db.scalars(select(EventSponsor).where(EventSponsor.market_id == market_id).order_by(EventSponsor.sponsor_id)).all()


@router.put("/sponsors/markets/{market_id}/{sponsor_id}")
def assign_sponsors(market_id: EntityId, sponsor_id: EntityId, body: Contribution, db: DB, user: OrganizerUser):
    market = editable_market(db, market_id)
    resource = locked(db, Sponsor, sponsor_id)
    row = db.get(EventSponsor, (market_id, sponsor_id))
    if resource.status != "Active" and row is None:
        raise ApiError(409, "resource_inactive", "資源已停用，無法新增配置。")
    return save(db, row or EventSponsor(market_id=market_id, sponsor_id=sponsor_id), body)


@router.delete("/sponsors/markets/{market_id}/{sponsor_id}", status_code=204)
def release_sponsors(market_id: EntityId, sponsor_id: EntityId, db: DB, user: OrganizerUser):
    editable_market(db, market_id)
    locked(db, Sponsor, sponsor_id)
    return remove(db, EventSponsor, (market_id, sponsor_id))


@router.get("/equipment")
def list_equipment(db: DB, user: OrganizerUser, options: Pagination):
    return page(db, select(Equipment).order_by(Equipment.equipment_id), options)


@router.post("/equipment", status_code=201)
def create_equipment(body: EquipmentInput, db: DB, user: OrganizerUser):
    return save(db, Equipment(), body)


@router.put("/equipment/{equipment_id}")
def update_equipment(equipment_id: EntityId, body: EquipmentInput, db: DB, user: OrganizerUser):
    row = locked(db, Equipment, equipment_id)
    if body.total_qty < row.total_qty:
        check_capacity(db, row, body.total_qty)
    return save(db, row, body)


@router.patch("/equipment/{equipment_id}/status")
def status_equipment(equipment_id: EntityId, body: Status, db: DB, user: OrganizerUser):
    return save(db, locked(db, Equipment, equipment_id), body)


@router.get("/equipment/markets/{market_id}")
def market_equipment(market_id: EntityId, db: DB, user: OrganizerUser):
    market_exists(db, market_id)
    return db.scalars(select(EventEquipment).where(EventEquipment.market_id == market_id).order_by(EventEquipment.equipment_id)).all()


@router.put("/equipment/markets/{market_id}/{equipment_id}")
def assign_equipment(market_id: EntityId, equipment_id: EntityId, body: Allocation, db: DB, user: OrganizerUser):
    market = editable_market(db, market_id)
    resource = locked(db, Equipment, equipment_id)
    row = db.get(EventEquipment, (market_id, equipment_id))
    if resource.status != "Active" and (row is None or body.qty > row.qty):
        raise ApiError(409, "resource_inactive", "資源已停用，無法新增配置。")
    check_capacity(db, resource, resource.total_qty, (market_id, market.start_date, market.end_date, body.qty))
    return save(db, row or EventEquipment(market_id=market_id, equipment_id=equipment_id), body)


@router.delete("/equipment/markets/{market_id}/{equipment_id}", status_code=204)
def release_equipment(market_id: EntityId, equipment_id: EntityId, db: DB, user: OrganizerUser):
    editable_market(db, market_id)
    locked(db, Equipment, equipment_id)
    return remove(db, EventEquipment, (market_id, equipment_id))


def eligible():
    return select(AppUser.user_id, AppUser.user_name).where(
        AppUser.status == "Active", AppUser.user_id.in_(
            select(UserRole.user_id).where(UserRole.role.in_(["Staff", "Organizer"]))
        )
    ).order_by(AppUser.user_id)


@router.get("/staff/eligible")
def eligible_staff(db: DB, user: OrganizerUser):
    return db.execute(eligible()).mappings().all()


@router.get("/staff/markets/{market_id}")
def market_staff(market_id: EntityId, db: DB, user: OrganizerUser):
    market_exists(db, market_id)
    return db.execute(select(AppUser.user_id, AppUser.user_name, StaffAssignment.duty)
                      .join(StaffAssignment).where(StaffAssignment.market_id == market_id)
                      .order_by(AppUser.user_id)).mappings().all()


@router.put("/staff/markets/{market_id}/{user_id}")
def assign_staff(market_id: EntityId, user_id: EntityId, body: Duty, db: DB, user: OrganizerUser):
    editable_market(db, market_id)
    locked(db, AppUser, user_id)
    if db.scalar(eligible().where(AppUser.user_id == user_id)) is None:
        raise ApiError(409, "ineligible_staff", "請選擇啟用中的工作人員或主辦人員。")
    row = db.get(StaffAssignment, (market_id, user_id))
    return save(db, row or StaffAssignment(market_id=market_id, user_id=user_id), body)


@router.delete("/staff/markets/{market_id}/{user_id}", status_code=204)
def release_staff(market_id: EntityId, user_id: EntityId, db: DB, user: OrganizerUser):
    editable_market(db, market_id)
    return remove(db, StaffAssignment, (market_id, user_id))


@router.get("/staff/me")
def personal_assignments(db: DB, user: StaffUser):
    rows = db.execute(select(MarketEvent, StaffAssignment.duty).join(StaffAssignment)
                      .where(StaffAssignment.user_id == user.user_id)
                      .order_by(MarketEvent.start_date.desc(), MarketEvent.market_id)).all()
    return [dict(market_name=m.market_name, market_id=m.market_id, status=m.status,
                 start_date=m.start_date, end_date=m.end_date, venue=m.venue.venue_name, duty=duty,
                 sessions=db.scalars(select(EventSession).where(EventSession.market_id == m.market_id)
                                     .order_by(EventSession.session_date, EventSession.start_time)).all())
            for m, duty in rows]
