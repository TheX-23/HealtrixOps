"""FastAPI application entrypoint, middleware, health check, and WebSocket endpoint."""

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, get_db, init_db
from app.models import chat as _chat_models  # noqa: F401
from app.routes import (
    ai,
    analytics,
    approvals,
    chat,
    executions,
    incidents,
    monitoring,
    runbooks,
    tickets,
)
from app.schemas.common import ok
from app.utils.logger import logger
from app.websocket.manager import manager
from seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and optionally seed demo data on startup."""
    init_db()
    if settings.AUTO_SEED_DEMO_DATA:
        db = SessionLocal()
        try:
            if seed_demo_data(db):
                logger.info("Seeded initial demo data into SQLite database")
        finally:
            db.close()
    logger.info("HealtrixOps Backend started", extra={"extra_data": {"env": settings.APP_ENV}})
    yield
    logger.info("HealtrixOps Backend shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Backend API for the Autonomous IT Incident Triage & Runbook Execution Agent. "
        "Connects monitoring, AI diagnosis, incident management, approvals, runbook execution, and analytics."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configurable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Safe global exception handlers (never expose internal stack traces)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(
        "Validation error",
        extra={"extra_data": {"path": str(request.url.path), "errors": exc.errors()}},
    )
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "message": "Invalid request payload",
            "data": {"errors": exc.errors()},
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled server exception",
        extra={"extra_data": {"path": str(request.url.path), "error": str(exc)}},
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "An internal server error occurred.",
            "data": None,
        },
    )


# Register REST routers
app.include_router(incidents.router)
app.include_router(tickets.router)
app.include_router(monitoring.router)
app.include_router(runbooks.router)
app.include_router(executions.router)
app.include_router(approvals.router)
app.include_router(analytics.router)
app.include_router(chat.router)
app.include_router(ai.router, prefix="/api/ai", tags=["AI Diagnostics"])


@app.get("/", tags=["Health"])
def root():
    """Return basic service info and useful API links."""
    return ok(
        data={"service": settings.APP_NAME, "docs": "/docs", "health": "/api/health"},
        message="HealtrixOps Backend is running",
    )


@app.get("/health", tags=["Health"], include_in_schema=False)
@app.get("/api/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    """Return backend health and SQLite database connection status."""
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database health check failed", extra={"extra_data": {"error": str(exc)}})
        db_status = "disconnected"
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "message": "Database connection failed",
                "data": {"status": "unhealthy", "database": db_status},
            },
        )

    return ok(
        data={
            "status": "healthy",
            "database": db_status,
            "ai_mode": "mock" if settings.USE_MOCK_AI or not settings.AI_MODULE_URL else "external",
            "execution_mode": (
                "mock"
                if settings.USE_MOCK_EXECUTION or not settings.EXECUTION_MODULE_URL
                else "external"
            ),
        },
        message="Backend is healthy",
    )


@app.websocket("/ws/incidents")
async def websocket_incidents(websocket: WebSocket):
    """Real-time WebSocket stream for incident, approval, and execution events."""
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection open; ignore or echo lightweight client pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
