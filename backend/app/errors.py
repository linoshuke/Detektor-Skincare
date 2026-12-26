from __future__ import annotations

import contextvars
import logging
import uuid
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

_REQUEST_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)

_MAX_FIELDS = 20
_MAX_FIELD_LOC = 128
_MAX_FIELD_MESSAGE = 200
_MAX_FIELD_TYPE = 64
_MAX_DETAIL = 300

_STATUS_CODES: dict[int, str] = {
    400: "BAD_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def get_request_id() -> str | None:
    return _REQUEST_ID.get()


def _request_id_for(request: Request | None, scope: dict[str, Any] | None = None) -> str:
    if request is not None:
        value = getattr(request.state, "request_id", None)
        if isinstance(value, str) and value:
            return value
    if scope is not None:
        value = (scope.get("state") or {}).get("request_id")
        if isinstance(value, str) and value:
            return value
    return _REQUEST_ID.get() or ""


def mark_error_logged(exc: BaseException) -> None:
    try:
        setattr(exc, "_error_logged", True)
    except AttributeError:
        pass


def error_code_for_status(status_code: int) -> str:
    if status_code in _STATUS_CODES:
        return _STATUS_CODES[status_code]
    return "INTERNAL_ERROR" if status_code >= 500 else "HTTP_ERROR"


def _default_detail(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Request failed"


def error_response(
    *,
    status_code: int,
    detail: str,
    request_id: str = "",
    code: str | None = None,
    headers: dict[str, str] | None = None,
    fields: list[dict[str, str]] | None = None,
) -> JSONResponse:
    error: dict[str, Any] = {
        "code": code or error_code_for_status(status_code),
        "request_id": request_id,
    }
    if fields:
        error["fields"] = fields
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "error": error},
        headers=headers,
    )


def _clean_text(value: Any, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def _validation_fields(exc: RequestValidationError) -> tuple[list[dict[str, str]], int]:
    errors = exc.errors()
    fields: list[dict[str, str]] = []
    for error in errors[:_MAX_FIELDS]:
        loc = ".".join(str(part) for part in (error.get("loc") or ())) or "request"
        fields.append(
            {
                "loc": _clean_text(loc, _MAX_FIELD_LOC),
                "message": _clean_text(error.get("msg") or "Invalid value", _MAX_FIELD_MESSAGE),
                "type": _clean_text(error.get("type") or "value_error", _MAX_FIELD_TYPE),
            }
        )
    return fields, len(errors)


def _validation_detail(fields: list[dict[str, str]], total: int) -> str:
    if not fields:
        return "Invalid request"
    first = fields[0]
    detail = f"{first['loc']}: {first['message']}"
    if total > 1:
        detail += f" (+{total - 1} more)"
    if len(detail) > _MAX_DETAIL:
        detail = detail[: _MAX_DETAIL - 3] + "..."
    return detail


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    status_code = int(exc.status_code)
    detail = exc.detail if isinstance(exc.detail, str) and exc.detail.strip() else _default_detail(status_code)
    if status_code == 500:
        detail = "Internal server error"
    headers = dict(exc.headers) if exc.headers else None
    return error_response(
        status_code=status_code,
        detail=detail,
        request_id=_request_id_for(request),
        headers=headers,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields, total = _validation_fields(exc)
    return error_response(
        status_code=422,
        detail=_validation_detail(fields, total),
        request_id=_request_id_for(request),
        code="VALIDATION_ERROR",
        fields=fields,
    )


class RequestIdMiddleware:
    """Attach a server-generated request id to every HTTP response and log context."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        token = _REQUEST_ID.set(request_id)

        async def send_with_request_id(message) -> None:
            if message.get("type") == "http.response.start":
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            _REQUEST_ID.reset(token)


class UnhandledErrorMiddleware:
    """Convert unexpected exceptions to the public JSON 500 contract.

    This is a plain ASGI middleware placed inside CORS and security headers so
    those headers are still applied to the generated error response.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def track_response(message) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_response)
        except Exception as exc:
            request_id = _request_id_for(None, scope)
            if not getattr(exc, "_error_logged", False):
                logger.exception(
                    "Unhandled API error request_id=%s method=%s path=%s",
                    request_id,
                    scope.get("method", ""),
                    scope.get("path", ""),
                )
            if response_started:
                raise
            response = error_response(
                status_code=500,
                detail="Internal server error",
                request_id=request_id,
                code="INTERNAL_ERROR",
            )
            await response(scope, receive, send)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
