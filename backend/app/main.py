from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import (
    RequestIdMiddleware,
    UnhandledErrorMiddleware,
    install_error_handlers,
)
from app.routers import admin, auth, chats, checks, health
from app.services.check_reaper import run_check_reaper
from app.services.checks import close_shared_services


@asynccontextmanager
async def lifespan(_app: FastAPI):
    interval_s = get_settings().check_reaper_interval_s
    task = asyncio.create_task(run_check_reaper(interval_s)) if interval_s > 0 else None
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        close_shared_services()


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_security()
    docs_url = "/docs" if settings.is_dev() else None
    redoc_url = "/redoc" if settings.is_dev() else None
    openapi_url = "/openapi.json" if settings.is_dev() else None
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )

    # Middleware order is added inside-out: the last added middleware is the
    # outermost one after Starlette's ServerErrorMiddleware. Final flow:
    # RequestId -> CORS -> security headers -> unhandled errors -> FastAPI.
    app.add_middleware(UnhandledErrorMiddleware)
    install_error_handlers(app)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith(settings.api_prefix) or response.status_code >= 400:
            response.headers["Cache-Control"] = "no-store"
        return response

    origins = settings.cors_origin_list()
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Accept"],
            expose_headers=["Retry-After", "X-Request-ID"],
        )

    app.add_middleware(RequestIdMiddleware)

    app.include_router(health.router)
    app.include_router(auth.router, prefix=settings.api_prefix)
    app.include_router(checks.router, prefix=settings.api_prefix)
    app.include_router(chats.router, prefix=settings.api_prefix)
    app.include_router(admin.router, prefix=settings.api_prefix)
    return app


app = create_app()

