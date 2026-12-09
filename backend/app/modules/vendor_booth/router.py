from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.enums import ActiveStatus, Role
from app.core.http import MAX_BIGINT, EntityId, Page, Paging, paging
from app.db.session import DB
from app.modules.accounts.security import CurrentUser, OptionalUser, OrganizerUser, check_roles
from app.modules.vendor_booth import service
from app.modules.vendor_booth.integrations import Integrations
from app.modules.vendor_booth.schemas import (
    ApplicationCreate, ApplicationReview, ApplicationRevision, ApplicationStatus, ApplicationView,
    AssignmentCreate, AssignmentStatus, AssignmentView, BoothCreate, BoothDraft, BoothState, BoothStatus,
    BoothView, CategoryDraft, CategoryView, ProductDraft, ProductView, StatusChange, VendorDraft, VendorPublic,
    VendorView,
)

router = APIRouter(tags=["module B"])
Pager = Annotated[Paging, Depends(paging)]
Search = Annotated[str, Query(max_length=100)]
OptionalId = Annotated[int | None, Query(ge=1, le=MAX_BIGINT)]


def _scope_owner(db, user, mine: bool):
    """Organizer 可看全部；只有 Vendor 角色或指定 mine=true 時限定為自己的品牌。"""
    if mine or Role.ORGANIZER not in check_roles(user, Role.VENDOR, Role.ORGANIZER).roles:
        return service.require_vendor(db, user, active=False)
    return None


# ------------------------------------------------------------ vendors
# 靜態的 /me 先於 /{vendor_id} 登記。

@router.get("/vendors", response_model=Page[VendorPublic])
def list_vendors(db: DB, page: Pager, q: Search = "", market_id: OptionalId = None):
    return service.vendor_page(db, page, q, market_id)


@router.post("/vendors", response_model=VendorView, status_code=status.HTTP_201_CREATED)
def add_vendor(payload: VendorDraft, db: DB, user: CurrentUser):
    return service.create_vendor(db, user, payload)


@router.get("/vendors/me", response_model=VendorView)
def read_my_vendor(db: DB, user: CurrentUser):
    return service.require_vendor(db, user, active=False)


@router.put("/vendors/me", response_model=VendorView)
def edit_my_vendor(payload: VendorDraft, db: DB, user: CurrentUser):
    return service.update_vendor(db, user, payload)


@router.get("/vendors/{vendor_id}", response_model=VendorPublic)
def read_vendor(vendor_id: EntityId, db: DB):
    return service.public_vendor(db, vendor_id)


# ------------------------------------------------------------ products
# /products/categories 先於 /products/{product_id} 登記。

@router.get("/products/categories", response_model=Page[CategoryView])
def list_categories(db: DB, page: Pager, q: Search = ""):
    return service.category_page(db, page, q)


@router.post("/products/categories", response_model=CategoryView, status_code=status.HTTP_201_CREATED)
def add_category(payload: CategoryDraft, db: DB, organizer: OrganizerUser):
    return service.save_category(db, payload)


@router.put("/products/categories/{category_id}", response_model=CategoryView)
def edit_category(category_id: EntityId, payload: CategoryDraft, db: DB, organizer: OrganizerUser):
    return service.save_category(db, payload, category_id)


@router.get("/products", response_model=Page[ProductView])
def list_products(
    db: DB, user: OptionalUser, page: Pager, q: Search = "", mine: bool = False,
    vendor_id: OptionalId = None, category_id: OptionalId = None, status: ActiveStatus | None = None,
):
    owner = service.require_vendor(db, user, active=False) if mine else None
    return service.product_page(db, page, owner=owner, q=q, vendor_id=vendor_id, category_id=category_id, status=status)


@router.post("/products", response_model=ProductView, status_code=status.HTTP_201_CREATED)
def add_product(payload: ProductDraft, db: DB, user: CurrentUser):
    return service.create_product(db, service.require_vendor(db, user), payload)


@router.get("/products/{product_id}", response_model=ProductView)
def read_product(product_id: EntityId, db: DB, user: OptionalUser):
    viewer = service.vendor_of(db, user) if user is not None and Role.VENDOR in user.roles else None
    return service.product_detail(db, product_id, viewer)


@router.put("/products/{product_id}", response_model=ProductView)
def edit_product(product_id: EntityId, payload: ProductDraft, db: DB, user: CurrentUser):
    return service.update_product(db, service.require_vendor(db, user), product_id, payload)


@router.patch("/products/{product_id}/status", response_model=ProductView)
def edit_product_status(product_id: EntityId, payload: StatusChange, db: DB, user: CurrentUser):
    return service.change_product_status(db, service.require_vendor(db, user), product_id, payload.status)


# ------------------------------------------------------------ booths

@router.get("/booths", response_model=Page[BoothView])
def list_booths(
    db: DB, organizer: OrganizerUser, page: Pager, q: Search = "",
    market_id: OptionalId = None, status: BoothStatus | None = None,
):
    return service.booth_page(db, page, q=q, market_id=market_id, status=status)


@router.post("/booths", response_model=BoothView, status_code=status.HTTP_201_CREATED)
def add_booth(payload: BoothCreate, db: DB, organizer: OrganizerUser):
    return service.create_booth(db, payload)


@router.put("/booths/{booth_id}", response_model=BoothView)
def edit_booth(booth_id: EntityId, payload: BoothDraft, db: DB, organizer: OrganizerUser):
    return service.update_booth(db, booth_id, payload)


@router.patch("/booths/{booth_id}/status", response_model=BoothView)
def edit_booth_status(booth_id: EntityId, payload: BoothState, db: DB, organizer: OrganizerUser):
    return service.change_booth_status(db, booth_id, payload.status)


# ------------------------------------------------------------ applications

@router.get("/applications", response_model=Page[ApplicationView])
def list_applications(
    db: DB, user: CurrentUser, page: Pager, q: Search = "", mine: bool = False,
    market_id: OptionalId = None, status: ApplicationStatus | None = None,
):
    owner = _scope_owner(db, user, mine)
    return service.application_page(db, page, owner=owner, q=q, market_id=market_id, status=status)


@router.post("/applications", response_model=ApplicationView, status_code=status.HTTP_201_CREATED)
def add_application(payload: ApplicationCreate, db: DB, user: CurrentUser):
    return service.create_application(db, service.require_vendor(db, user), payload)


@router.patch("/applications/{application_id}", response_model=ApplicationView)
def edit_application(application_id: EntityId, payload: ApplicationRevision, db: DB, user: CurrentUser):
    return service.revise_application(db, service.require_vendor(db, user), application_id, payload)


@router.post("/applications/{application_id}/withdraw", response_model=ApplicationView)
def withdraw_application(application_id: EntityId, db: DB, user: CurrentUser):
    return service.withdraw_application(db, service.require_vendor(db, user), application_id)


@router.patch("/applications/{application_id}/review", response_model=ApplicationView)
def review_application(
    application_id: EntityId, payload: ApplicationReview, db: DB, organizer: OrganizerUser, integrations: Integrations,
):
    return service.review_application(db, application_id, payload.status, integrations)


# ------------------------------------------------------------ assignments

@router.get("/assignments", response_model=Page[AssignmentView])
def list_assignments(
    db: DB, user: CurrentUser, page: Pager, q: Search = "", mine: bool = False,
    market_id: OptionalId = None, status: AssignmentStatus | None = None,
):
    owner = _scope_owner(db, user, mine)
    return service.assignment_page(db, page, owner=owner, q=q, market_id=market_id, status=status)


@router.post("/assignments", response_model=AssignmentView, status_code=status.HTTP_201_CREATED)
def add_assignment(payload: AssignmentCreate, db: DB, organizer: OrganizerUser):
    return service.create_assignment(db, payload.application_id, payload.booth_id)


@router.post("/assignments/{assignment_id}/cancel", response_model=AssignmentView)
def cancel_assignment(assignment_id: EntityId, db: DB, organizer: OrganizerUser, integrations: Integrations):
    return service.cancel_assignment(db, assignment_id, integrations)
