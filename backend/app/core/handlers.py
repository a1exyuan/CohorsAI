import logging
import uuid
from collections.abc import Iterable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.core.exceptions import CohorsException

logger = logging.getLogger(__name__)


def _validation_error_response(request: Request, errors: Iterable[Any]) -> JSONResponse:
    """把 pydantic / FastAPI 校验错误统一包装成 API_CONTRACT §3.2 格式。"""
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    field_errors: dict[str, str] = {}
    for e in errors:
        loc = [str(x) for x in e["loc"]]
        # FastAPI 在 loc 前会加 "body" / "query" / "path"，去掉以保持字段名干净
        if loc and loc[0] in ("body", "query", "path", "header", "cookie"):
            loc = loc[1:]
        key = ".".join(loc) if loc else "_"
        field_errors[key] = str(e.get("msg", ""))
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "请求参数有误",
                "fieldErrors": field_errors,
                "requestId": request_id,
            },
            "meta": {"requestId": request_id},
        },
    )


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(CohorsException)
    async def cohors_exception_handler(request: Request, exc: CohorsException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "requestId": request_id,
                },
                "meta": {"requestId": request_id},
            },
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _validation_error_response(request, exc.errors())

    @app.exception_handler(ValidationError)
    async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
        return _validation_error_response(request, exc.errors())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
        logger.exception("未处理异常 request_id=%s", request_id)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务器开小差了，请稍后重试",
                    "requestId": request_id,
                },
                "meta": {"requestId": request_id},
            },
        )
