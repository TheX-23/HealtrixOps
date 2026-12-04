"""Analytics and incident trend aggregation service."""

from collections import defaultdict
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models.execution import Approval, Execution
from app.models.incident import Incident


class AnalyticsService:
    """Computes operational KPIs and time-series incident trends."""

    def get_overview(self, db: Session) -> Dict[str, Any]:
        incidents = db.query(Incident).all()
        total_incidents = len(incidents)
        resolved_incidents = sum(1 for i in incidents if i.status == "RESOLVED")
        active_incidents = sum(1 for i in incidents if i.status not in ("RESOLVED", "FAILED"))
        critical_incidents = sum(1 for i in incidents if i.severity == "CRITICAL")

        pending_approvals = (
            db.query(Approval).filter(Approval.approval_status == "PENDING").count()
        )
        successful_executions = (
            db.query(Execution).filter(Execution.execution_status == "SUCCESS").count()
        )
        failed_executions = (
            db.query(Execution).filter(Execution.execution_status == "FAILED").count()
        )

        resolution_durations = []
        for inc in incidents:
            if inc.status == "RESOLVED" and inc.resolved_at and inc.created_at:
                created = inc.created_at
                resolved = inc.resolved_at
                # Normalize naive/aware datetimes for SQLite compatibility
                if created.tzinfo is not None:
                    created = created.replace(tzinfo=None)
                if resolved.tzinfo is not None:
                    resolved = resolved.replace(tzinfo=None)
                diff_seconds = max(0.0, (resolved - created).total_seconds())
                resolution_durations.append(diff_seconds)

        avg_resolution_seconds = (
            round(sum(resolution_durations) / len(resolution_durations), 2)
            if resolution_durations
            else 0.0
        )

        return {
            "total_incidents": total_incidents,
            "resolved_incidents": resolved_incidents,
            "active_incidents": active_incidents,
            "critical_incidents": critical_incidents,
            "pending_approvals": pending_approvals,
            "successful_executions": successful_executions,
            "failed_executions": failed_executions,
            "average_resolution_time_seconds": avg_resolution_seconds,
        }

    def get_trends(self, db: Session) -> List[Dict[str, Any]]:
        """Group incident counts by date (YYYY-MM-DD) and severity."""
        incidents = db.query(Incident).order_by(Incident.created_at.asc()).all()
        buckets: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0, "total": 0}
        )

        for inc in incidents:
            date_key = inc.created_at.strftime("%Y-%m-%d") if inc.created_at else "unknown"
            sev = inc.severity if inc.severity in ("LOW", "MEDIUM", "HIGH", "CRITICAL") else "MEDIUM"
            buckets[date_key][sev] += 1
            buckets[date_key]["total"] += 1

        return [{"date": date_key, **counts} for date_key, counts in sorted(buckets.items())]


analytics_service = AnalyticsService()
