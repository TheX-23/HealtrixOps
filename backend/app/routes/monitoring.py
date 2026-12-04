"""Infrastructure monitoring metrics, status, and event ingestion endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_monitoring, require_monitoring_read
from app.database import get_db
from app.schemas.common import ok
from app.schemas.incident import IncidentResponse, MonitoringEventCreate
from app.services.monitoring_service import monitoring_service

router = APIRouter(prefix="/api/monitoring", tags=["Monitoring"])


@router.get("/metrics", dependencies=[Depends(require_monitoring_read)])
async def get_system_metrics():
    """Return live host CPU, memory, disk usage, uptime, process health, and service probes."""
    metrics = await monitoring_service.collect_metrics()
    return ok(data=metrics, message="System metrics retrieved successfully")


@router.get("/status", dependencies=[Depends(require_monitoring_read)])
def get_monitoring_status():
    """Return background monitoring loop state, thresholds, and collection telemetry."""
    return ok(
        data=monitoring_service.get_status(),
        message="Monitoring status retrieved successfully",
    )


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def ingest_monitoring_event(
    payload: MonitoringEventCreate,
    auth: AuthContext = Depends(require_monitoring),
    db: Session = Depends(get_db),
):
    """Receive authenticated monitoring alerts and create or deduplicate incidents."""
    result = await monitoring_service.ingest_external_event(
        db, payload, actor=auth.actor
    )
    incident = result["incident"]
    msg = (
        "Monitoring event deduplicated into existing incident"
        if result["deduplicated"]
        else "Monitoring event ingested and incident created"
    )
    return ok(
        data=IncidentResponse.model_validate(incident).model_dump(mode="json"),
        message=msg,
    )
