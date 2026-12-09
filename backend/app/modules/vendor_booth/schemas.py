from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.enums import ActiveStatus, MarketStatus
from app.core.http import MAX_BIGINT
from app.modules.accounts.schemas import RequestBody

Identifier = Annotated[int, Field(ge=1, le=MAX_BIGINT)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2, allow_inf_nan=False)]


class BoothStatus(StrEnum):
    OPEN = "Open"
    CLOSED = "Closed"


class ApplicationStatus(StrEnum):
    PENDING = "Pending"
    APPROVED = "Approved"
    WAITLISTED = "Waitlisted"
    REJECTED = "Rejected"
    CANCELLED = "Cancelled"


class AssignmentStatus(StrEnum):
    ACTIVE = "Active"
    CANCELLED = "Cancelled"


# 品牌
class VendorDraft(RequestBody):
    brand_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    description: Note | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20, pattern=r"^[0-9+\-#() ]+$")]


class VendorView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vendor_id: int
    user_id: int
    brand_name: str
    description: str | None
    phone: str
    status: ActiveStatus


class VendorPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vendor_id: int
    brand_name: str
    description: str | None
    status: ActiveStatus


# 分類與商品
class CategoryDraft(RequestBody):
    category_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class CategoryView(CategoryDraft):
    model_config = ConfigDict(from_attributes=True)

    category_id: int


class ProductDraft(RequestBody):
    category_id: Identifier
    product_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Note | None = None
    base_price: Money


class ProductView(BaseModel):
    product_id: int
    vendor_id: int
    brand_name: str
    category_id: int
    category_name: str
    product_name: str
    description: str | None
    base_price: Decimal
    status: ActiveStatus


class StatusChange(RequestBody):
    status: ActiveStatus


# 攤位
class BoothDraft(RequestBody):
    booth_no: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    area: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None = None
    rental_fee: Money


class BoothCreate(BoothDraft):
    market_id: Identifier


class BoothState(RequestBody):
    status: BoothStatus


class BoothView(BaseModel):
    booth_id: int
    market_id: int
    booth_no: str
    area: str | None
    rental_fee: Decimal
    status: BoothStatus
    active_assignment_id: int | None = None
    assigned_vendor_id: int | None = None
    assigned_brand_name: str | None = None


# 申請
class ApplicationCreate(RequestBody):
    market_id: Identifier
    application_note: Note | None = None


class ApplicationRevision(RequestBody):
    application_note: Note | None = None


class ApplicationReview(RequestBody):
    status: ApplicationStatus


class ApplicationView(BaseModel):
    application_id: int
    vendor_id: int
    brand_name: str
    market_id: int
    market_name: str
    market_status: MarketStatus
    application_start: datetime
    application_end: datetime
    apply_time: datetime
    application_note: str | None
    status: ApplicationStatus
    active_assignment_id: int | None = None
    active_booth_id: int | None = None
    active_booth_no: str | None = None


# 分配
class AssignmentCreate(RequestBody):
    application_id: Identifier
    booth_id: Identifier


class AssignmentView(BaseModel):
    assignment_id: int
    application_id: int
    booth_id: int
    booth_no: str
    area: str | None
    rental_fee: Decimal
    market_id: int
    market_name: str
    vendor_id: int
    brand_name: str
    assigned_time: datetime
    status: AssignmentStatus
