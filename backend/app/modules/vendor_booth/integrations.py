from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class VendorBoothIntegrations:
    """C 模組提供的回呼。回呼沿用 B 的 Session 與交易，只能查詢、鎖定、寫入或 flush。

    ``cancel_pending_assignment_orders(db, assignment_id)`` 取消該分配的 Pending 訂單、
    寫入 ``cancelled_time`` 並回補庫存。B 呼叫前已持有市集與分配的 ``FOR UPDATE`` 鎖。
    """

    cancel_pending_assignment_orders: Callable[[Session, int], None] | None = None


def vendor_booth_integrations(request: Request) -> VendorBoothIntegrations:
    return getattr(request.app.state, "vendor_booth_integrations", None) or VendorBoothIntegrations()


Integrations = Annotated[VendorBoothIntegrations, Depends(vendor_booth_integrations)]
