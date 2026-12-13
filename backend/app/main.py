"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import get_client_ip
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import rate_limiter
from app.db.seed import seed_rbac
from app.db.session import SessionLocal

settings = get_settings()
configure_logging(level=settings.LOG_LEVEL, fmt=settings.LOG_FORMAT)
logger = get_logger(__name__)

REQUEST_COUNT = Counter(
    "panel_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "panel_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            seed_rbac(db)
        logger.info("control_plane_started", app_name=settings.APP_NAME, env=settings.APP_ENV)
    except SQLAlchemyError as exc:
        logger.warning("startup_database_not_ready", detail=str(exc))
    yield
    logger.info("control_plane_stopped")


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version=settings.APP_VERSION,
    description="Modular multi-tenant hosting control plane API.",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.middleware("http")
async def observability_and_rate_limit_middleware(request: Request, call_next):
    start = time.perf_counter()
    if request.url.path.startswith("/api/v1/"):
        ip = get_client_ip(request) or "unknown"
        allowed, _ = rate_limiter.allow(f"api:{ip}", settings.RATE_LIMIT_REQUESTS_PER_MINUTE, 60)
        if not allowed:
            return Response(
                content='{"error":{"code":"rate_limited","message":"Rate limit exceeded"}}',
                status_code=429,
                media_type="application/json",
            )

    response = await call_next(request)
    duration = time.perf_counter() - start
    REQUEST_COUNT.labels(request.method, request.url.path, str(response.status_code)).inc()
    REQUEST_LATENCY.labels(request.method, request.url.path).observe(duration)
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=round(duration * 1000, 2),
    )
    return response


@app.get("/api/v1/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "product_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


@app.get("/api/v1/ready", tags=["Health"])
def readiness_check() -> Response:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return Response(
            content='{"status":"ready","database":"connected"}',
            status_code=200,
            media_type="application/json",
        )
    except SQLAlchemyError:
        return Response(
            content='{"status":"not_ready","database":"disconnected"}',
            status_code=503,
            media_type="application/json",
        )


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(api_v1_router)
