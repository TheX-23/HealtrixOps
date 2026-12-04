"""Infrastructure monitoring metrics and event ingestion endpoints."""

import time
import psutil
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import ok
from app.schemas.incident import IncidentCreate, IncidentResponse, MonitoringEventCreate
from app.services.incident_service import incident_service

router = APIRouter(prefix="/api/monitoring", tags=["Monitoring"])


@router.get("/metrics")
def get_system_metrics():
    """Return live host CPU, memory, disk usage, and system uptime."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    uptime_seconds = max(0, int(time.time() - psutil.boot_time()))

    metrics = {
        "cpu_usage_percent": round(cpu_percent, 2),
        "memory_usage_percent": round(memory.percent, 2),
        "memory_used_mb": round(memory.used / (1024 * 1024), 2),
        "memory_total_mb": round(memory.total / (1024 * 1024), 2),
        "disk_usage_percent": round(disk.percent, 2),
        "disk_used_gb": round(disk.used / (1024 * 1024 * 1024), 2),
        "disk_total_gb": round(disk.total / (1024 * 1024 * 1024), 2),
        "system_uptime_seconds": uptime_seconds,
    }
    return ok(data=metrics, message="System metrics retrieved successfully")


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def ingest_monitoring_event(
    payload: MonitoringEventCreate, db: Session = Depends(get_db)
):
    """Receive monitoring alerts from Member 4's monitoring module and trigger triage."""
    incident_payload = IncidentCreate(
        title=payload.title,
        description=payload.description,
        source=payload.source,
        severity=payload.severity,
        logs=payload.logs,
        metrics=payload.metrics,
        auto_analyze=True,
    )
    incident = await incident_service.create_incident(
        db, incident_payload, actor=payload.source
    )
    return ok(
        data=IncidentResponse.model_validate(incident).model_dump(mode="json"),
        message="Monitoring event ingested and incident created",
    )
