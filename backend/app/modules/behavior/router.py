from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.db.session import DB
from app.core.http import MAX_BIGINT
from app.modules.accounts.security import OptionalUser
from app.modules.markets.models import MarketEvent
from app.modules.vendor_booth.models import Product, ProductCategory, VendorProfile

router = APIRouter(prefix="/behavior", tags=["behavior"])


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    session_id: UUID
    action: Literal["search_market", "view_market", "search_product", "view_product", "view_vendor"]
    market_id: Annotated[int | None, Field(gt=0, le=MAX_BIGINT)] = None
    product_id: Annotated[int | None, Field(gt=0, le=MAX_BIGINT)] = None
    vendor_id: Annotated[int | None, Field(gt=0, le=MAX_BIGINT)] = None
    category_id: Annotated[int | None, Field(gt=0, le=MAX_BIGINT)] = None
    keyword: str | None = Field(default=None, max_length=100)
    result_count: int | None = Field(default=None, ge=0)
    filters: dict[Literal["status", "date_from", "date_to", "min_price", "max_price"], Annotated[str, Field(max_length=100)]] = Field(default_factory=dict, max_length=5)


@router.post("/events", status_code=204)
def observe(payload: Observation, request: Request, user: OptionalUser, db: DB):
    fields = payload.model_dump(exclude_none=True, exclude={"event_id", "session_id", "action"})
    # Validate referenced public resources. Event payloads have no access to transaction events.
    for field, model, pk in (("market_id", MarketEvent, MarketEvent.market_id),
                             ("product_id", Product, Product.product_id),
                             ("vendor_id", VendorProfile, VendorProfile.vendor_id),
                             ("category_id", ProductCategory, ProductCategory.category_id)):
        if field in fields:
            statement = select(pk).where(pk == fields[field])
            if model is MarketEvent:
                statement = statement.where(MarketEvent.status != "Planning")
            elif model is not ProductCategory:
                statement = statement.where(model.status == "Active")
            if db.scalar(statement) is None:
                return Response(status_code=204)
    request.app.state.behavior.record(str(payload.event_id), payload.action, str(payload.session_id),
                                     user.user_id if user else None, **fields)
    return Response(status_code=204)
