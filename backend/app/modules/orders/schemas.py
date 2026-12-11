from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.core.http import MAX_BIGINT
from app.modules.accounts.schemas import RequestBody

MAX_STOCK = 1_000_000
MAX_LINE_QTY = 999
MAX_ORDER_LINES = 50

Id = Annotated[int, Field(ge=1, le=MAX_BIGINT)]
Price = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class InventoryStatus(StrEnum):
    ON_SALE = "OnSale"
    OFF_SALE = "OffSale"


class OrderStatus(StrEnum):
    PENDING = "Pending"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class OrderScope(StrEnum):
    """Which workspace a multi-role account is acting from."""

    CUSTOMER = "customer"
    VENDOR = "vendor"


class OrderWindow(StrEnum):
    OPEN = "open"
    UPCOMING = "upcoming"
    CLOSED = "closed"


class InventoryDraft(RequestBody):
    """Create an inventory row (stocked_qty required) or change price and sale status.

    remaining_qty is never accepted: it is derived from stock and orders.
    """

    selling_price: Price
    status: InventoryStatus = InventoryStatus.ON_SALE
    stocked_qty: Annotated[int, Field(ge=0, le=MAX_STOCK)] | None = None


class Restock(RequestBody):
    qty: Annotated[int, Field(ge=1, le=MAX_STOCK)]


class OrderLine(RequestBody):
    product_id: Id
    qty: Annotated[int, Field(ge=1, le=MAX_LINE_QTY)]


class OrderDraft(RequestBody):
    assignment_id: Id
    request_token: UUID
    items: Annotated[list[OrderLine], Field(min_length=1, max_length=MAX_ORDER_LINES)]

    @model_validator(mode="after")
    def distinct_products(self) -> Self:
        if len({line.product_id for line in self.items}) != len(self.items):
            raise ValueError("同一商品請合併為一行，再送出預訂")
        return self

    def quantities(self) -> dict[int, int]:
        return {line.product_id: line.qty for line in self.items}


class PublicInventory(BaseModel):
    assignment_id: int
    product_id: int
    product_name: str
    description: str | None
    category_id: int
    category_name: str
    vendor_id: int
    brand_name: str
    booth_no: str
    market_id: int
    market_name: str
    selling_price: Decimal
    remaining_qty: int
    order_window: OrderWindow


class BrandOption(BaseModel):
    vendor_id: int
    brand_name: str


class CategoryOption(BaseModel):
    category_id: int
    category_name: str


class InventoryFacets(BaseModel):
    brands: list[BrandOption]
    categories: list[CategoryOption]
    order_window: OrderWindow | None


class ManagedInventory(BaseModel):
    assignment_id: int
    product_id: int
    product_name: str
    product_status: str
    market_id: int
    market_name: str
    market_status: str
    booth_no: str
    assignment_status: str
    stocked_qty: int
    remaining_qty: int
    pending_qty: int
    completed_qty: int
    selling_price: Decimal
    status: InventoryStatus


class AssignmentOption(BaseModel):
    assignment_id: int
    market_id: int
    market_name: str
    market_status: str
    start_date: date
    end_date: date
    booth_no: str


class ProductOption(BaseModel):
    product_id: int
    product_name: str
    category_name: str
    base_price: Decimal


class InventoryOptions(BaseModel):
    brand_name: str | None
    assignments: list[AssignmentOption]
    products: list[ProductOption]


class OrderItemView(BaseModel):
    product_id: int
    product_name: str
    unit_price: Decimal
    qty: int
    subtotal: Decimal


class OrderView(BaseModel):
    order_id: int
    status: OrderStatus
    order_time: datetime
    pickup_deadline: datetime
    is_overdue: bool
    completed_time: datetime | None
    cancelled_time: datetime | None
    total_amount: Decimal
    request_token: UUID
    assignment_id: int
    market_id: int
    market_name: str
    booth_no: str
    brand_name: str
    customer_name: str
    items: list[OrderItemView]
