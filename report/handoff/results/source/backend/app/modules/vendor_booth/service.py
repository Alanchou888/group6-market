"""B 模組：攤商品牌、商品、攤位、申請與分配。

鎖定順序沿用交接文件：市集 → 申請 → 攤位 → 分配 → （C）訂單與庫存。
同類資源依主鍵排序取鎖，取得鎖之後在同一交易重新檢查狀態。
"""

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.enums import ActiveStatus, MarketStatus, Role
from app.core.http import ApiError, Page, Paging
from app.modules.accounts.models import AppUser
from app.modules.accounts.security import check_roles
from app.modules.markets.integrations import run_in_market_transaction
from app.modules.markets.models import MarketEvent
from app.modules.orders.models import CustomerOrder, Inventory, OrderItem
from app.modules.vendor_booth.integrations import VendorBoothIntegrations
from app.modules.vendor_booth.models import (
    Booth, BoothApplication, BoothAssignment, Product, ProductCategory, VendorProfile,
)
from app.modules.vendor_booth.schemas import (
    ApplicationCreate, ApplicationRevision, ApplicationStatus, ApplicationView, AssignmentStatus, AssignmentView,
    BoothCreate, BoothDraft, BoothStatus, BoothView, CategoryDraft, ProductDraft, ProductView, VendorDraft,
)

S = ApplicationStatus
# 審核可接受的轉換。Approved → Cancelled 為主辦處理的退出。
REVIEW_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.APPROVED, S.WAITLISTED, S.REJECTED},
    S.WAITLISTED: {S.APPROVED, S.REJECTED},
    S.APPROVED: {S.CANCELLED},
}
EDITABLE_APPLICATION = {S.PENDING, S.WAITLISTED}
LIVE_MARKETS = {MarketStatus.PLANNING, MarketStatus.APPLYING, MarketStatus.READY, MarketStatus.ONGOING}
REVIEW_MARKETS = {MarketStatus.APPLYING, MarketStatus.READY}
ASSIGN_MARKETS = {MarketStatus.APPLYING, MarketStatus.READY, MarketStatus.ONGOING}

CONSTRAINT_ERRORS = {
    "uq_vendor_profile_user_id": ("vendor_profile_exists", "這個帳號已建立品牌資料。"),
    "uq_product_category_category_name": ("category_name_taken", "已有相同名稱的商品分類。"),
    "uq_booth_market_id_booth_no": ("booth_no_taken", "同一場市集已有相同的攤位編號。"),
    "uq_booth_application_vendor_id_market_id": ("application_exists", "此品牌已申請過這場市集。"),
    "uq_booth_assignment_active_application": ("application_already_assigned", "此申請已有生效中的攤位分配。"),
    "uq_booth_assignment_active_booth": ("booth_already_assigned", "此攤位已有生效中的分配。"),
}


def _commit(db: Session) -> None:
    """提交並將唯一約束轉為 409，整筆交易回滾。"""
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint in CONSTRAINT_ERRORS:
            code, message = CONSTRAINT_ERRORS[constraint]
            raise ApiError(409, code, message) from error
        raise


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint in CONSTRAINT_ERRORS:
            code, message = CONSTRAINT_ERRORS[constraint]
            raise ApiError(409, code, message) from error
        raise


def _page(db: Session, query, order_by, page: Paging, mapper) -> Page:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.execute(query.order_by(*order_by).offset(page.offset).limit(page.page_size)).all()
    return Page(items=[mapper(row) for row in rows], total=total, **page.model_dump())


def _lock_market(db: Session, market_id: int, *, share: bool = False) -> MarketEvent:
    market = db.scalar(
        select(MarketEvent).where(MarketEvent.market_id == market_id)
        .with_for_update(read=share).execution_options(populate_existing=True)
    )
    if market is None:
        raise ApiError(404, "market_not_found", "找不到這場市集。")
    return market


def _require_market_status(market: MarketEvent, allowed: set, action: str) -> None:
    if market.status not in allowed:
        raise ApiError(409, "market_status_conflict", f"市集目前為 {market.status}，無法{action}。")


# ---------------------------------------------------------------- 品牌

def vendor_of(db: Session, user: AppUser, *, lock: bool = False) -> VendorProfile | None:
    query = select(VendorProfile).where(VendorProfile.user_id == user.user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def require_vendor(db: Session, user: AppUser | None, *, active: bool = True) -> VendorProfile:
    user = check_roles(user, Role.VENDOR)
    vendor = vendor_of(db, user)
    if vendor is None:
        raise ApiError(404, "vendor_profile_required", "請先建立品牌資料。")
    if active and vendor.status != ActiveStatus.ACTIVE:
        raise ApiError(403, "vendor_inactive", "此品牌已停用，無法進行這項操作。")
    return vendor


def vendor_page(db: Session, page: Paging, q: str = "", market_id: int | None = None) -> Page:
    query = select(VendorProfile).where(VendorProfile.status == ActiveStatus.ACTIVE)
    if market_id is not None:
        # 公開市集頁的「參展攤商」：該場（非規劃中）有生效分配的品牌。
        exhibiting = (
            select(BoothApplication.vendor_id)
            .join(BoothAssignment, BoothAssignment.application_id == BoothApplication.application_id)
            .join(MarketEvent, MarketEvent.market_id == BoothApplication.market_id)
            .where(
                BoothApplication.market_id == market_id, BoothAssignment.status == AssignmentStatus.ACTIVE,
                MarketEvent.status != MarketStatus.PLANNING,
            )
        )
        query = query.where(VendorProfile.vendor_id.in_(exhibiting))
    if term := q.strip():
        query = query.where(or_(
            VendorProfile.brand_name.icontains(term, autoescape=True),
            VendorProfile.description.icontains(term, autoescape=True),
        ))
    return _page(db, query, (VendorProfile.brand_name, VendorProfile.vendor_id), page, lambda row: row[0])


def public_vendor(db: Session, vendor_id: int) -> VendorProfile:
    vendor = db.get(VendorProfile, vendor_id)
    if vendor is None or vendor.status != ActiveStatus.ACTIVE:
        raise ApiError(404, "vendor_not_found", "找不到這個品牌。")
    return vendor


def create_vendor(db: Session, user: AppUser, payload: VendorDraft) -> VendorProfile:
    check_roles(user, Role.VENDOR)
    if vendor_of(db, user) is not None:
        raise ApiError(409, "vendor_profile_exists", "這個帳號已建立品牌資料。")
    vendor = VendorProfile(user_id=user.user_id, **payload.model_dump())
    db.add(vendor)
    _commit(db)
    return vendor


def update_vendor(db: Session, user: AppUser, payload: VendorDraft) -> VendorProfile:
    check_roles(user, Role.VENDOR)
    vendor = vendor_of(db, user, lock=True)
    if vendor is None:
        raise ApiError(404, "vendor_profile_required", "請先建立品牌資料。")
    for key, value in payload.model_dump().items():
        setattr(vendor, key, value)
    _commit(db)
    return vendor


# ---------------------------------------------------------------- 分類

def category_page(db: Session, page: Paging, q: str = "") -> Page:
    query = select(ProductCategory)
    if term := q.strip():
        query = query.where(ProductCategory.category_name.icontains(term, autoescape=True))
    return _page(db, query, (ProductCategory.category_name, ProductCategory.category_id), page, lambda row: row[0])


def _check_category_name(db: Session, name: str, category_id: int | None = None) -> None:
    query = select(ProductCategory.category_id).where(func.lower(ProductCategory.category_name) == name.lower())
    if category_id is not None:
        query = query.where(ProductCategory.category_id != category_id)
    if db.scalar(select(query.exists())):
        raise ApiError(409, "category_name_taken", "已有相同名稱的商品分類。")


def save_category(db: Session, payload: CategoryDraft, category_id: int | None = None) -> ProductCategory:
    _check_category_name(db, payload.category_name, category_id)
    if category_id is None:
        category = ProductCategory(category_name=payload.category_name)
        db.add(category)
    else:
        category = db.get(ProductCategory, category_id, with_for_update=True)
        if category is None:
            raise ApiError(404, "category_not_found", "找不到這個商品分類。")
        category.category_name = payload.category_name
    _commit(db)
    return category


# ---------------------------------------------------------------- 商品

def _product_query():
    return (
        select(Product, VendorProfile.brand_name, ProductCategory.category_name)
        .join(VendorProfile, Product.vendor_id == VendorProfile.vendor_id)
        .join(ProductCategory, Product.category_id == ProductCategory.category_id)
    )


def _product_view(row) -> ProductView:
    product, brand_name, category_name = row
    return ProductView(
        product_id=product.product_id, vendor_id=product.vendor_id, brand_name=brand_name,
        category_id=product.category_id, category_name=category_name, product_name=product.product_name,
        description=product.description, base_price=product.base_price, status=product.status,
    )


def product_page(
    db: Session, page: Paging, *, owner: VendorProfile | None = None, q: str = "",
    vendor_id: int | None = None, category_id: int | None = None, status: ActiveStatus | None = None,
) -> Page[ProductView]:
    query = _product_query()
    if owner is not None:
        query = query.where(Product.vendor_id == owner.vendor_id)
        if status is not None:
            query = query.where(Product.status == status)
    else:
        query = query.where(Product.status == ActiveStatus.ACTIVE, VendorProfile.status == ActiveStatus.ACTIVE)
        if vendor_id is not None:
            query = query.where(Product.vendor_id == vendor_id)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if term := q.strip():
        query = query.where(or_(
            Product.product_name.icontains(term, autoescape=True),
            Product.description.icontains(term, autoescape=True),
            VendorProfile.brand_name.icontains(term, autoescape=True),
        ))
    return _page(db, query, (Product.product_name, Product.product_id), page, _product_view)


def product_detail(db: Session, product_id: int, viewer: VendorProfile | None) -> ProductView:
    row = db.execute(_product_query().where(Product.product_id == product_id)).first()
    if row is None:
        raise ApiError(404, "product_not_found", "找不到這項商品。")
    product = row[0]
    owned = viewer is not None and viewer.vendor_id == product.vendor_id
    visible = product.status == ActiveStatus.ACTIVE and db.get(VendorProfile, product.vendor_id).status == ActiveStatus.ACTIVE
    if not (owned or visible):
        raise ApiError(404, "product_not_found", "找不到這項商品。")
    return _product_view(row)


def _require_category(db: Session, category_id: int) -> None:
    if db.get(ProductCategory, category_id) is None:
        raise ApiError(422, "category_not_found", "請選擇存在的商品分類。")


def _owned_product(db: Session, vendor: VendorProfile, product_id: int) -> Product:
    product = db.get(Product, product_id, with_for_update=True, populate_existing=True)
    if product is None:
        raise ApiError(404, "product_not_found", "找不到這項商品。")
    if product.vendor_id != vendor.vendor_id:
        raise ApiError(403, "not_resource_owner", "此商品屬於其他品牌。")
    return product


def create_product(db: Session, vendor: VendorProfile, payload: ProductDraft) -> ProductView:
    _require_category(db, payload.category_id)
    product = Product(vendor_id=vendor.vendor_id, **payload.model_dump())
    db.add(product)
    _commit(db)
    return product_detail(db, product.product_id, vendor)


def update_product(db: Session, vendor: VendorProfile, product_id: int, payload: ProductDraft) -> ProductView:
    product = _owned_product(db, vendor, product_id)
    _require_category(db, payload.category_id)
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    _commit(db)
    return product_detail(db, product_id, vendor)


def change_product_status(db: Session, vendor: VendorProfile, product_id: int, status: ActiveStatus) -> ProductView:
    product = _owned_product(db, vendor, product_id)
    product.status = status
    _commit(db)
    return product_detail(db, product_id, vendor)


# ---------------------------------------------------------------- 攤位

def _booth_query():
    active = aliased(BoothAssignment)
    return (
        select(Booth, active.assignment_id, VendorProfile.vendor_id, VendorProfile.brand_name)
        .outerjoin(active, and_(active.booth_id == Booth.booth_id, active.status == AssignmentStatus.ACTIVE))
        .outerjoin(BoothApplication, BoothApplication.application_id == active.application_id)
        .outerjoin(VendorProfile, VendorProfile.vendor_id == BoothApplication.vendor_id)
    )


def _booth_view(row) -> BoothView:
    booth, assignment_id, vendor_id, brand_name = row
    return BoothView(
        booth_id=booth.booth_id, market_id=booth.market_id, booth_no=booth.booth_no, area=booth.area,
        rental_fee=booth.rental_fee, status=booth.status, active_assignment_id=assignment_id,
        assigned_vendor_id=vendor_id, assigned_brand_name=brand_name,
    )


def booth_page(
    db: Session, page: Paging, *, q: str = "", market_id: int | None = None, status: BoothStatus | None = None,
) -> Page[BoothView]:
    query = _booth_query()
    if market_id is not None:
        query = query.where(Booth.market_id == market_id)
    if status is not None:
        query = query.where(Booth.status == status)
    if term := q.strip():
        query = query.where(or_(Booth.booth_no.icontains(term, autoescape=True), Booth.area.icontains(term, autoescape=True)))
    return _page(db, query, (Booth.market_id, Booth.booth_no, Booth.booth_id), page, _booth_view)


def booth_detail(db: Session, booth_id: int) -> BoothView:
    row = db.execute(_booth_query().where(Booth.booth_id == booth_id)).first()
    if row is None:
        raise ApiError(404, "booth_not_found", "找不到這個攤位。")
    return _booth_view(row)


def _find_booth(db: Session, booth_id: int) -> Booth:
    booth = db.get(Booth, booth_id)
    if booth is None:
        raise ApiError(404, "booth_not_found", "找不到這個攤位。")
    return booth


def _lock_booth(db: Session, booth_id: int) -> Booth:
    booth = db.get(Booth, booth_id, with_for_update=True, populate_existing=True)
    if booth is None:
        raise ApiError(404, "booth_not_found", "找不到這個攤位。")
    return booth


def _check_booth_no(db: Session, market_id: int, booth_no: str, booth_id: int | None = None) -> None:
    query = select(Booth.booth_id).where(Booth.market_id == market_id, Booth.booth_no == booth_no)
    if booth_id is not None:
        query = query.where(Booth.booth_id != booth_id)
    if db.scalar(select(query.exists())):
        raise ApiError(409, "booth_no_taken", "同一場市集已有相同的攤位編號。")


def create_booth(db: Session, payload: BoothCreate) -> BoothView:
    market = _lock_market(db, payload.market_id)
    _require_market_status(market, LIVE_MARKETS, "新增攤位")
    _check_booth_no(db, market.market_id, payload.booth_no)
    booth = Booth(**payload.model_dump())
    db.add(booth)
    _commit(db)
    return booth_detail(db, booth.booth_id)


def update_booth(db: Session, booth_id: int, payload: BoothDraft) -> BoothView:
    market = _lock_market(db, _find_booth(db, booth_id).market_id)
    _require_market_status(market, LIVE_MARKETS, "調整攤位")
    booth = _lock_booth(db, booth_id)
    _check_booth_no(db, booth.market_id, payload.booth_no, booth_id)
    for key, value in payload.model_dump().items():
        setattr(booth, key, value)
    _commit(db)
    return booth_detail(db, booth_id)


def _active_assignments(db: Session, *, application_id: int | None = None, booth_id: int | None = None) -> list[BoothAssignment]:
    conditions = []
    if application_id is not None:
        conditions.append(BoothAssignment.application_id == application_id)
    if booth_id is not None:
        conditions.append(BoothAssignment.booth_id == booth_id)
    return list(db.scalars(
        select(BoothAssignment)
        .where(BoothAssignment.status == AssignmentStatus.ACTIVE, or_(*conditions))
        .order_by(BoothAssignment.assignment_id)
        .with_for_update().execution_options(populate_existing=True)
    ))


def change_booth_status(db: Session, booth_id: int, status: BoothStatus) -> BoothView:
    market = _lock_market(db, _find_booth(db, booth_id).market_id)
    booth = _lock_booth(db, booth_id)
    if booth.status != status:
        _require_market_status(market, LIVE_MARKETS, "變更攤位狀態")
        if status == BoothStatus.CLOSED and _active_assignments(db, booth_id=booth_id):
            raise ApiError(409, "booth_has_assignment", "此攤位仍有生效中的分配，請先取消分配再關閉。")
        booth.status = status
        _commit(db)
    return booth_detail(db, booth_id)


# ---------------------------------------------------------------- 申請

def _application_query():
    active = aliased(BoothAssignment)
    assigned_booth = aliased(Booth)
    return (
        select(
            BoothApplication, VendorProfile.brand_name, MarketEvent.market_name, MarketEvent.status,
            MarketEvent.application_start, MarketEvent.application_end,
            active.assignment_id, assigned_booth.booth_id, assigned_booth.booth_no,
        )
        .join(VendorProfile, VendorProfile.vendor_id == BoothApplication.vendor_id)
        .join(MarketEvent, MarketEvent.market_id == BoothApplication.market_id)
        .outerjoin(active, and_(active.application_id == BoothApplication.application_id, active.status == AssignmentStatus.ACTIVE))
        .outerjoin(assigned_booth, assigned_booth.booth_id == active.booth_id)
    )


def _application_view(row) -> ApplicationView:
    application, brand, market_name, market_status, start, end, assignment_id, booth_id, booth_no = row
    return ApplicationView(
        application_id=application.application_id, vendor_id=application.vendor_id, brand_name=brand,
        market_id=application.market_id, market_name=market_name, market_status=market_status,
        application_start=start, application_end=end, apply_time=application.apply_time,
        application_note=application.application_note, status=application.status,
        active_assignment_id=assignment_id, active_booth_id=booth_id, active_booth_no=booth_no,
    )


def application_page(
    db: Session, page: Paging, *, owner: VendorProfile | None = None, q: str = "",
    market_id: int | None = None, status: ApplicationStatus | None = None,
) -> Page[ApplicationView]:
    query = _application_query()
    if owner is not None:
        query = query.where(BoothApplication.vendor_id == owner.vendor_id)
    if market_id is not None:
        query = query.where(BoothApplication.market_id == market_id)
    if status is not None:
        query = query.where(BoothApplication.status == status)
    if term := q.strip():
        query = query.where(or_(
            VendorProfile.brand_name.icontains(term, autoescape=True),
            MarketEvent.market_name.icontains(term, autoescape=True),
        ))
    return _page(db, query, (BoothApplication.apply_time.desc(), BoothApplication.application_id.desc()), page, _application_view)


def application_detail(db: Session, application_id: int) -> ApplicationView:
    row = db.execute(_application_query().where(BoothApplication.application_id == application_id)).first()
    if row is None:
        raise ApiError(404, "application_not_found", "找不到這筆申請。")
    return _application_view(row)


def _find_application(db: Session, application_id: int) -> BoothApplication:
    application = db.get(BoothApplication, application_id)
    if application is None:
        raise ApiError(404, "application_not_found", "找不到這筆申請。")
    return application


def _lock_application(db: Session, application_id: int) -> BoothApplication:
    application = db.get(BoothApplication, application_id, with_for_update=True, populate_existing=True)
    if application is None:
        raise ApiError(404, "application_not_found", "找不到這筆申請。")
    return application


def _require_application_window(db: Session, market: MarketEvent) -> None:
    """用資料庫時間判斷申請期間，避免應用伺服器時鐘誤差。"""
    window = db.scalar(select(and_(
        MarketEvent.application_start <= func.now(), func.now() < MarketEvent.application_end,
    )).where(MarketEvent.market_id == market.market_id))
    if market.status != MarketStatus.APPLYING or not window:
        raise ApiError(409, "application_closed", "這場市集目前不在攤位申請期間。")


def create_application(db: Session, vendor: VendorProfile, payload: ApplicationCreate) -> ApplicationView:
    market = _lock_market(db, payload.market_id, share=True)
    if market.status == MarketStatus.PLANNING:
        raise ApiError(404, "market_not_found", "找不到這場市集。")
    _require_application_window(db, market)
    existing = db.scalar(
        select(BoothApplication)
        .where(BoothApplication.vendor_id == vendor.vendor_id, BoothApplication.market_id == market.market_id)
        .with_for_update()
    )
    if existing is not None:
        if existing.status != S.CANCELLED:
            raise ApiError(409, "application_exists", "此品牌已申請過這場市集。")
        # 同品牌同場只保留一筆。撤回後在申請期間內重新送出，沿用原本的申請代號。
        existing.status = S.PENDING
        existing.application_note = payload.application_note
        existing.apply_time = func.now()
        application = existing
    else:
        application = BoothApplication(
            vendor_id=vendor.vendor_id, market_id=market.market_id, application_note=payload.application_note,
        )
        db.add(application)
    _commit(db)
    return application_detail(db, application.application_id)


def _owned_application(db: Session, vendor: VendorProfile, application_id: int) -> tuple[MarketEvent, BoothApplication]:
    candidate = _find_application(db, application_id)
    if candidate.vendor_id != vendor.vendor_id:
        raise ApiError(403, "not_resource_owner", "此申請屬於其他品牌。")
    market = _lock_market(db, candidate.market_id, share=True)
    application = _lock_application(db, application_id)
    if application.status not in EDITABLE_APPLICATION:
        raise ApiError(409, "application_locked", "只有待審或候補中的申請可以修改或撤回。")
    return market, application


def revise_application(db: Session, vendor: VendorProfile, application_id: int, payload: ApplicationRevision) -> ApplicationView:
    market, application = _owned_application(db, vendor, application_id)
    _require_market_status(market, LIVE_MARKETS, "修改申請")
    application.application_note = payload.application_note
    _commit(db)
    return application_detail(db, application_id)


def withdraw_application(db: Session, vendor: VendorProfile, application_id: int) -> ApplicationView:
    _, application = _owned_application(db, vendor, application_id)
    application.status = S.CANCELLED
    _commit(db)
    return application_detail(db, application_id)


def review_application(
    db: Session, application_id: int, status: ApplicationStatus, integrations: VendorBoothIntegrations,
) -> ApplicationView:
    market = _lock_market(db, _find_application(db, application_id).market_id)
    application = _lock_application(db, application_id)
    if status == application.status:
        return application_detail(db, application_id)
    if status not in REVIEW_TRANSITIONS.get(application.status, set()):
        raise ApiError(409, "invalid_application_transition", f"申請無法從 {application.status} 改為 {status}。")
    if application.status == S.APPROVED:
        # 通過後的退出：先依取消交易釋放生效中的分配。
        _require_market_status(market, ASSIGN_MARKETS, "處理退出")
        for assignment in _active_assignments(db, application_id=application_id):
            _release_assignment(db, assignment, integrations)
    else:
        _require_market_status(market, REVIEW_MARKETS, "審核申請")
    application.status = status
    _commit(db)
    return application_detail(db, application_id)


# ---------------------------------------------------------------- 分配

def _assignment_query():
    return (
        select(
            BoothAssignment, Booth.booth_no, Booth.area, Booth.rental_fee, Booth.market_id, MarketEvent.market_name,
            VendorProfile.vendor_id, VendorProfile.brand_name,
        )
        .join(Booth, Booth.booth_id == BoothAssignment.booth_id)
        .join(MarketEvent, MarketEvent.market_id == Booth.market_id)
        .join(BoothApplication, BoothApplication.application_id == BoothAssignment.application_id)
        .join(VendorProfile, VendorProfile.vendor_id == BoothApplication.vendor_id)
    )


def _assignment_view(row) -> AssignmentView:
    assignment, booth_no, area, fee, market_id, market_name, vendor_id, brand = row
    return AssignmentView(
        assignment_id=assignment.assignment_id, application_id=assignment.application_id, booth_id=assignment.booth_id,
        booth_no=booth_no, area=area, rental_fee=fee, market_id=market_id, market_name=market_name,
        vendor_id=vendor_id, brand_name=brand, assigned_time=assignment.assigned_time, status=assignment.status,
    )


def assignment_page(
    db: Session, page: Paging, *, owner: VendorProfile | None = None, q: str = "",
    market_id: int | None = None, status: AssignmentStatus | None = None,
) -> Page[AssignmentView]:
    query = _assignment_query()
    if owner is not None:
        query = query.where(VendorProfile.vendor_id == owner.vendor_id)
    if market_id is not None:
        query = query.where(Booth.market_id == market_id)
    if status is not None:
        query = query.where(BoothAssignment.status == status)
    if term := q.strip():
        query = query.where(or_(
            VendorProfile.brand_name.icontains(term, autoescape=True),
            Booth.booth_no.icontains(term, autoescape=True),
            MarketEvent.market_name.icontains(term, autoescape=True),
        ))
    return _page(db, query, (BoothAssignment.assigned_time.desc(), BoothAssignment.assignment_id.desc()), page, _assignment_view)


def assignment_detail(db: Session, assignment_id: int) -> AssignmentView:
    row = db.execute(_assignment_query().where(BoothAssignment.assignment_id == assignment_id)).first()
    if row is None:
        raise ApiError(404, "assignment_not_found", "找不到這筆攤位分配。")
    return _assignment_view(row)


def create_assignment(db: Session, application_id: int, booth_id: int) -> AssignmentView:
    # 1. 先查出候選市集（不鎖），確認申請與攤位同場。
    candidate_application = _find_application(db, application_id)
    candidate_booth = _find_booth(db, booth_id)
    if candidate_application.market_id != candidate_booth.market_id:
        raise ApiError(409, "market_mismatch", "申請與攤位必須屬於同一場市集。")
    # 2. 依序上鎖：市集 → 申請 → 攤位 → 相關分配，持鎖後重新檢查。
    market = _lock_market(db, candidate_booth.market_id)
    _require_market_status(market, ASSIGN_MARKETS, "分配攤位")
    application = _lock_application(db, application_id)
    booth = _lock_booth(db, booth_id)
    if application.market_id != market.market_id or booth.market_id != market.market_id:
        raise ApiError(409, "market_mismatch", "申請與攤位必須屬於同一場市集。")
    if application.status != S.APPROVED:
        raise ApiError(409, "application_not_approved", "只有已通過的申請可以分配攤位。")
    if booth.status != BoothStatus.OPEN:
        raise ApiError(409, "booth_closed", "攤位已關閉，無法分配。")
    for active in _active_assignments(db, application_id=application_id, booth_id=booth_id):
        if active.booth_id == booth_id:
            raise ApiError(409, "booth_already_assigned", "此攤位已有生效中的分配。")
        raise ApiError(409, "application_already_assigned", "此申請已有生效中的攤位分配。")
    assignment = BoothAssignment(application_id=application_id, booth_id=booth_id)
    db.add(assignment)
    # 3. 兩個 Active 部分唯一索引是最後防線，違反時回 409 並整筆回滾。
    _flush(db)
    _commit(db)
    return assignment_detail(db, assignment.assignment_id)


def _pending_orders(assignment_id: int):
    return select(CustomerOrder.order_id).where(
        CustomerOrder.assignment_id == assignment_id, CustomerOrder.status == "Pending",
    )


def _release_assignment(db: Session, assignment: BoothAssignment, integrations: VendorBoothIntegrations) -> None:
    """取消分配、處理退出共用的前置檢查。呼叫前須持有市集與分配鎖。"""
    if assignment.status != AssignmentStatus.ACTIVE:
        raise ApiError(409, "assignment_not_active", "此分配已取消。")
    assignment_id = assignment.assignment_id
    pending_ids = set(db.scalars(_pending_orders(assignment_id)))
    if pending_ids:
        callback = integrations.cancel_pending_assignment_orders
        if callback is None:
            raise ApiError(409, "orders_integration_required", "此分配仍有待處理訂單，須先完成訂單取消及庫存回補。")
        lines = db.execute(
            select(OrderItem.product_id, OrderItem.qty)
            .where(OrderItem.order_id.in_(pending_ids))
        ).all()
        before = {
            product_id: remaining for product_id, remaining in db.execute(
                select(Inventory.product_id, Inventory.remaining_qty).where(Inventory.assignment_id == assignment_id)
            )
        }
        expected = dict(before)
        for product_id, qty in lines:
            if product_id not in expected:
                raise ApiError(409, "order_inventory_inconsistent", "待處理訂單缺少對應庫存。")
            expected[product_id] += qty
        run_in_market_transaction(db, callback, assignment_id)
        cancelled = set(db.scalars(
            select(CustomerOrder.order_id)
            .where(CustomerOrder.order_id.in_(pending_ids), CustomerOrder.status == "Cancelled")
            .execution_options(populate_existing=True)
        ))
        if cancelled != pending_ids or db.scalar(select(_pending_orders(assignment_id).exists())):
            raise ApiError(409, "pending_orders_remain", "訂單取消程序尚有未處理的訂單。")
        after = {
            product_id: remaining for product_id, remaining in db.execute(
                select(Inventory.product_id, Inventory.remaining_qty).where(Inventory.assignment_id == assignment_id)
                .execution_options(populate_existing=True)
            )
        }
        if after != expected:
            raise ApiError(409, "inventory_restore_incomplete", "訂單取消的庫存回補量不符。")
    assignment.status = AssignmentStatus.CANCELLED


def cancel_assignment(db: Session, assignment_id: int, integrations: VendorBoothIntegrations) -> AssignmentView:
    candidate = db.get(BoothAssignment, assignment_id)
    if candidate is None:
        raise ApiError(404, "assignment_not_found", "找不到這筆攤位分配。")
    market = _lock_market(db, _find_booth(db, candidate.booth_id).market_id)
    _require_market_status(market, ASSIGN_MARKETS, "取消分配")
    _lock_application(db, candidate.application_id)
    _lock_booth(db, candidate.booth_id)
    assignment = db.get(BoothAssignment, assignment_id, with_for_update=True, populate_existing=True)
    try:
        _release_assignment(db, assignment, integrations)
        _commit(db)
    except Exception:
        db.rollback()
        raise
    return assignment_detail(db, assignment_id)
