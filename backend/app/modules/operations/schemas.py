from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.core.enums import ActiveStatus


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class SponsorInput(Input):
    sponsor_name: str = Field(min_length=1, max_length=100)
    contact_name: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=20)
    email: str | None = Field(None, max_length=100)


class Contribution(Input):
    sponsor_amount: Decimal = Field(Decimal(0), ge=0, max_digits=12, decimal_places=2)
    sponsor_content: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def has_contribution(self):
        if not self.sponsor_amount and not self.sponsor_content:
            raise ValueError("請輸入正數金額或實物贊助內容。")
        return self


class Duty(Input):
    duty: str = Field(min_length=1, max_length=100)


class EquipmentInput(Input):
    equipment_name: str = Field(min_length=1, max_length=100)
    total_qty: int = Field(ge=0, le=2147483647)


class Allocation(Input):
    qty: int = Field(gt=0, le=2147483647)


class Status(Input):
    status: ActiveStatus
