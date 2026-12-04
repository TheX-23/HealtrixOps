"""Analytics and trend reporting endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.database import get_db
from app.schemas.common import ok
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/overview", dependencies=[Depends(require_operator)])
def get_analytics_overview(db: Session = Depends(get_db)):
    overview = analytics_service.get_overview(db)
    return ok(data=overview, message="Analytics overview retrieved successfully")


@router.get("/trends", dependencies=[Depends(require_operator)])
def get_analytics_trends(db: Session = Depends(get_db)):
    trends = analytics_service.get_trends(db)
    return ok(data=trends, message="Incident trends retrieved successfully")
