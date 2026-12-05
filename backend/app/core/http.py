import logging
from typing import Annotated, Generic, TypeVar

from fastapi import APIRouter, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException

log = logging.getLogger(__name__)
MAX_BIGINT = (1 << 63) - 1
EntityId = Annotated[int, Path(ge=1, le=MAX_BIGINT)]


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def error_response(exc: ApiError) -> JSONResponse:
    error = {"code": exc.code, "message": exc.message}
    if exc.details is not None:
        error["details"] = exc.details
    return JSONResponse({"error": error}, status_code=exc.status)


def pending_module_routes(module: str, *paths: str) -> APIRouter:
    router = APIRouter(tags=[f"module {module}"])

    def pending():
        raise ApiError(501, "module_pending", f"此功能由 {module} 模組開發，目前待整合。")

    for path in paths:
        router.add_api_route(
            f"/{path}", pending, methods=["GET"], name=f"{path}_pending",
            responses={501: {"description": "模組待整合"}},
        )
    return router


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def application_error(request: Request, exc: ApiError):
        return error_response(exc)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        fields = [
            {"field": ".".join(map(str, item["loc"])), "message": item["msg"]}
            for item in exc.errors()
        ]
        return error_response(ApiError(422, "invalid_input", "請檢查欄位格式或必填內容。", fields))

    @app.exception_handler(HTTPException)
    async def protocol_error(request: Request, exc: HTTPException):
        messages = {404: "找不到這個資源。", 405: "此資源不支援這個操作。"}
        response = error_response(ApiError(exc.status_code, f"http_{exc.status_code}", messages.get(exc.status_code, "無法完成請求。")))
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(IntegrityError)
    async def invalid_database_write(request: Request, exc: IntegrityError):
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        errors = {
            "uq_app_user_email_lower": ("email_taken", "這個電子郵件已註冊。"),
            "ex_market_event_venue_dates": ("venue_date_overlap", "同一場地已有日期重疊的市集。"),
            "ex_event_session_market_time": ("session_overlap", "此市集已有重疊的營業時段。"),
            "uq_event_session_market_id_session_date_start_time": ("session_overlap", "此市集已有相同開始時間的營業時段。"),
            "ck_event_session_market_dates": ("session_outside_market", "時段日期須落在活動期間。"),
            "ck_event_session_application_deadline": ("application_deadline", "申請截止須早於首個營業時段。"),
        }
        code, message = errors.get(constraint, ("data_conflict", "資料與現有紀錄或資料庫限制衝突。"))
        return error_response(ApiError(409, code, message))

    @app.exception_handler(OperationalError)
    async def database_unavailable(request: Request, exc: OperationalError):
        log.error("Database operation failed (%s)", type(exc.orig).__name__)
        return error_response(ApiError(503, "database_unavailable", "暫時無法連接資料庫，請稍後再試。"))


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int


class Paging(BaseModel):
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def paging(
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
) -> Paging:
    return Paging(page=page, page_size=page_size)
