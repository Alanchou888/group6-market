from datetime import date, time
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.enums import MarketStatus
from app.core.http import MAX_BIGINT
from app.modules.accounts.schemas import RequestBody
from app.modules.venues.schemas import VenueView


class MarketDraft(RequestBody):
    venue_id: Annotated[int, Field(ge=1, le=MAX_BIGINT)]
    market_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    start_date: date
    end_date: date
    application_start: AwareDatetime
    application_end: AwareDatetime

    @model_validator(mode="after")
    def ordered_dates(self) -> Self:
        if self.start_date > self.end_date:
            raise ValueError("活動結束日不得早於開始日")
        if self.application_start > self.application_end:
            raise ValueError("申請截止不得早於申請開放時間")
        return self


class MarketState(RequestBody):
    status: MarketStatus


class MarketView(MarketDraft):
    model_config = ConfigDict(from_attributes=True)

    market_id: int
    status: MarketStatus
    venue: VenueView


class SessionDraft(RequestBody):
    session_date: date
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def ordered_times(self) -> Self:
        if self.start_time.tzinfo is not None or self.end_time.tzinfo is not None:
            raise ValueError("營業時間請填臺北當地時間")
        if self.start_time >= self.end_time:
            raise ValueError("開始時間須早於結束時間")
        return self


class SessionView(SessionDraft):
    model_config = ConfigDict(from_attributes=True)

    session_id: int
    market_id: int


class MarketDetail(MarketView):
    sessions: list[SessionView]
