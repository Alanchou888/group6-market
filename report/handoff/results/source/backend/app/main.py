from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from sqlalchemy import text

from app.core.config import Settings
from app.core.http import ApiError, error_response, install_error_handlers
from app.db import models as _models  # Register the complete ORM metadata before serving.
from app.db.session import DB, make_engine, make_session_factory
from app.modules.accounts.router import auth, users
from app.modules.markets.integrations import MarketIntegrations
from app.modules.markets.router import router as markets
from app.modules.operations.service import validate_equipment_dates
from app.modules.operations.router import router as operations
from app.modules.orders.router import router as orders
from app.modules.orders.service import cancel_pending_assignment_orders, cancel_pending_market_orders
from app.modules.vendor_booth.integrations import VendorBoothIntegrations
from app.modules.vendor_booth.router import router as vendor_booth
from app.modules.venues.router import router as venues
from app.modules.behavior.store import BehaviorStore
from app.modules.behavior.router import router as behavior

@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.settings = Settings.from_environment()
    engine = make_engine()
    application.state.session_factory = make_session_factory(engine)
    application.state.behavior = BehaviorStore()
    application.state.behavior.initialize()
    try:
        yield
    finally:
        application.state.behavior.close()
        engine.dispose()


def create_app(
    integrations: MarketIntegrations | None = None,
    vendor_booth_integrations: VendorBoothIntegrations | None = None,
) -> FastAPI:
    application = FastAPI(
        title="集日市集管理 API",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    application.state.market_integrations = integrations or MarketIntegrations()
    application.state.vendor_booth_integrations = vendor_booth_integrations or VendorBoothIntegrations()
    install_error_handlers(application)

    @application.middleware("http")
    async def same_origin_for_writes(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if (origin and origin not in request.app.state.settings.origins) or (
                request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return error_response(ApiError(403, "origin_forbidden", "這個網站來源無法修改資料。"))
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    api = APIRouter(prefix="/api/v1")

    @api.get("/health", tags=["system"])
    def health(db: DB) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    for router in (auth, users, venues, markets, vendor_booth, orders, operations, behavior):
        api.include_router(router)
    application.include_router(api)
    return application


# The served app wires the module C callbacks into A's market cancellation and B's assignment
# release. create_app() itself stays without callbacks so tests can exercise the unwired paths.
app = create_app(
    MarketIntegrations(cancel_pending_orders=cancel_pending_market_orders, validate_equipment_dates=validate_equipment_dates),
    VendorBoothIntegrations(cancel_pending_assignment_orders=cancel_pending_assignment_orders),
)
