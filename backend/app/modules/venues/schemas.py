from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.core.enums import ActiveStatus
from app.modules.accounts.schemas import RequestBody


class VenueDraft(RequestBody):
    venue_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    postal_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6)] | None = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class VenueStatus(RequestBody):
    status: ActiveStatus


class VenueView(VenueDraft):
    model_config = ConfigDict(from_attributes=True)

    venue_id: int
    status: ActiveStatus


class VenueOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    venue_id: int
    venue_name: str
