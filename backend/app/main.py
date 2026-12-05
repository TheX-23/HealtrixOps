"""FastAPI application entrypoint, middleware, health check, and WebSocket endpoint."""

import asyncio
from contextlib import asynccontextmanager
import json
from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import (
    AuthContext,
    _extract_token,
    require_admin,
    resolve_token,
    validate_auth_configuration,
)
from app.config import settings
from app.database import SessionLocal, get_db, init_db
from app.models import chat as _chat_models  # noqa: F401
from app.routes import (
    ai,
    analytics,
    chat,
    approvals,
    auth,
    executions,
    incidents,
    monitoring,
    runbooks,
    tickets,
)
from app.schemas.common import ok
from app.utils.logger import logger
from app.websocket.manager import manager
from app.services.monitoring_service import monitoring_service
from seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate auth configuration, initialize database, and manage background monitoring."""
    validate_auth_configuration()
    init_db()
    if settings.AUTO_SEED_DEMO_DATA:
        db = SessionLocal()
        try:
            if seed_demo_data(db):
                logger.info("Seeded initial demo data into SQLite database")
        finally:
            db.close()
    db = SessionLocal()
    try:
        from app.services.execution_service import execution_service

        execution_service.reconcile_in_flight_on_startup(db)
    finally:
        db.close()
    monitoring_service.start()
    logger.info("HealtrixOps Backend started", extra={"extra_data": {"env": settings.APP_ENV}})
    yield
    await monitoring_service.stop()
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
app.include_router(auth.router)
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


@app.get("/api/audit-logs", tags=["Audit"], dependencies=[Depends(require_admin)])
def list_all_audit_logs(limit: int = 100, db: Session = Depends(get_db)):
    """Return recent immutable audit logs including preserved records from deleted incidents."""
    from app.models.audit import AuditLog
    from app.schemas.execution import AuditLogResponse

    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .limit(min(max(limit, 1), 500))
        .all()
    )
    data = [AuditLogResponse.model_validate(log).model_dump(mode="json") for log in logs]
    return ok(data=data, message="Audit logs retrieved successfully")


@app.websocket("/ws/incidents")
async def websocket_incidents(websocket: WebSocket):
    """Authenticated real-time WebSocket stream for incident, approval, and execution events."""
    # Disallow tokens in URL query strings so credentials never appear in access logs
    if any(
        key in websocket.query_params
        for key in ("token", "api_key", "access_token", "auth", "x-api-key")
    ):
        await websocket.close(code=1008)
        return

    try:
        validate_auth_configuration()
    except RuntimeError:
        await websocket.close(code=1011)
        return

    allowed_ws_roles = {"admin", "operator"}
    if not settings.AUTH_ENABLED:
        await manager.connect(websocket, already_accepted=False)
    else:
        header_token = _extract_token(
            websocket.headers.get("authorization"),
            websocket.headers.get("x-api-key"),
            websocket.headers.get("x-admin-token"),
        )
        if header_token is not None:
            auth_ctx = resolve_token(header_token)
            if not auth_ctx or auth_ctx.role not in allowed_ws_roles:
                await websocket.close(code=1008)
                return
            await manager.connect(websocket, already_accepted=False)
        else:
            # Browser-compatible first-message auth handshake before joining broadcast pool
            await websocket.accept()
            try:
                raw_msg = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
                parsed = json.loads(raw_msg)
                if not isinstance(parsed, dict) or parsed.get("type") != "auth":
                    raise ValueError("Expected auth handshake frame")
                token = str(parsed.get("token") or "").strip()
                auth_ctx: AuthContext | None = resolve_token(token)
                if not auth_ctx or auth_ctx.role not in allowed_ws_roles:
                    raise PermissionError("Unauthorized WebSocket role or invalid token")
            except (asyncio.TimeoutError, ValueError, PermissionError, json.JSONDecodeError, WebSocketDisconnect):
                try:
                    await websocket.send_json(
                        {"event": "auth_error", "data": {"detail": "Authentication failed"}}
                    )
                except Exception:
                    pass
                try:
                    await websocket.close(code=1008)
                except Exception:
                    pass
                return

            await websocket.send_json(
                {"event": "auth_ok", "data": {"actor": auth_ctx.actor, "role": auth_ctx.role}}
            )
            await manager.connect(websocket, already_accepted=True)

    try:
        while True:
            # Keep connection open; ignore lightweight client pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
