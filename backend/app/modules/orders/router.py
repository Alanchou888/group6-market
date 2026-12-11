from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.enums import Role
from app.core.http import MAX_BIGINT, EntityId, Page, Paging, paging
from app.db.session import DB
from app.modules.accounts.models import AppUser
from app.modules.accounts.security import CurrentUser, require_roles
from app.modules.orders import service
from app.modules.orders.schemas import (
    InventoryDraft, InventoryFacets, InventoryOptions, InventoryStatus, ManagedInventory, OrderDraft, OrderScope,
    OrderStatus, OrderView, PublicInventory, Restock,
)

router = APIRouter(tags=["module C"])

OptionalId = Annotated[int | None, Query(ge=1, le=MAX_BIGINT)]
PriceBound = Annotated[Decimal | None, Query(ge=0, max_digits=10, decimal_places=2)]
VendorUser = Annotated[AppUser, Depends(require_roles(Role.VENDOR))]
CustomerUser = Annotated[AppUser, Depends(require_roles(Role.CUSTOMER))]
Scope = Annotated[OrderScope, Query(description="customer 查本人訂單；vendor 查自己攤位的訂單")]
PageQuery = Annotated[Paging, Depends(paging)]


@router.get("/inventory", response_model=Page[PublicInventory])
def browse_inventory(
    db: DB, page: PageQuery, market_id: OptionalId = None, vendor_id: OptionalId = None,
    category_id: OptionalId = None, min_price: PriceBound = None, max_price: PriceBound = None,
    q: Annotated[str, Query(max_length=100)] = "",
):
    return service.browse_inventory(
        db, page, market_id=market_id, vendor_id=vendor_id, category_id=category_id,
        min_price=min_price, max_price=max_price, q=q,
    )


@router.get("/inventory/facets", response_model=InventoryFacets)
def inventory_facets(db: DB, market_id: OptionalId = None):
    return service.inventory_facets(db, market_id)


@router.get("/inventory/manage", response_model=Page[ManagedInventory])
def managed_inventory(
    db: DB, vendor: VendorUser, page: PageQuery, assignment_id: OptionalId = None,
    status: InventoryStatus | None = None,
):
    return service.managed_inventory_page(db, vendor, page, assignment_id=assignment_id, status=status)


@router.get("/inventory/manage/options", response_model=InventoryOptions)
def inventory_options(db: DB, vendor: VendorUser):
    return service.inventory_options(db, vendor)


@router.put("/inventory/{assignment_id}/{product_id}", response_model=ManagedInventory)
def save_inventory(
    assignment_id: EntityId, product_id: EntityId, payload: InventoryDraft, response: Response, db: DB, vendor: VendorUser,
):
    view, created = service.save_inventory(db, vendor, assignment_id, product_id, payload)
    if created:
        response.status_code = status.HTTP_201_CREATED
    return view


@router.post("/inventory/{assignment_id}/{product_id}/restock", response_model=ManagedInventory)
def restock_inventory(assignment_id: EntityId, product_id: EntityId, payload: Restock, db: DB, vendor: VendorUser):
    return service.restock_inventory(db, vendor, assignment_id, product_id, payload.qty)


@router.post("/orders", response_model=OrderView, status_code=status.HTTP_201_CREATED,
             responses={200: {"description": "相同 request_token 與內容的重送，回傳原訂單"}})
def place_order(payload: OrderDraft, response: Response, request: Request, db: DB, customer: CustomerUser):
    order, created = service.place_order(db, customer, payload)
    if not created:
        response.status_code = status.HTTP_200_OK
    request.app.state.behavior.record(f"place_order:{order.order_id}", "place_order", f"user:{order.user_id}",
                                     order.user_id, order_id=order.order_id, assignment_id=order.assignment_id)
    return service.order_view(db, order.order_id)


@router.get("/orders", response_model=Page[OrderView])
def list_orders(
    db: DB, user: CurrentUser, scope: Scope, page: PageQuery, status: OrderStatus | None = None,
    assignment_id: OptionalId = None,
):
    return service.order_page(db, user, scope, page, status=status, assignment_id=assignment_id)


@router.get("/orders/{order_id}", response_model=OrderView)
def read_order(order_id: EntityId, db: DB, user: CurrentUser, scope: Scope):
    return service.read_order(db, user, order_id, scope)


@router.post("/orders/{order_id}/complete", response_model=OrderView)
def complete_order(order_id: EntityId, request: Request, db: DB, vendor: VendorUser):
    order = service.complete_order(db, vendor, order_id)
    request.app.state.behavior.record(f"complete_order:{order.order_id}", "complete_order", f"user:{order.user_id}",
                                     order.user_id, order_id=order.order_id, assignment_id=order.assignment_id)
    return service.order_view(db, order.order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderView)
def cancel_order(order_id: EntityId, db: DB, user: CurrentUser, scope: Scope):
    order = service.cancel_order(db, user, order_id, scope)
    return service.order_view(db, order.order_id)
