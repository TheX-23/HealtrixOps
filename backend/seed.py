"""Seed script for populating realistic demo incidents, tickets, executions, approvals, and audit logs."""

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket


def seed_demo_data(db: Session) -> bool:
    """Insert demo records if the incidents table is empty. Returns True if seeded."""
    if db.query(Incident).count() > 0:
        return False

    now = datetime.now(timezone.utc)

    # 1. Server Down – CRITICAL (AWAITING_APPROVAL)
    inc1 = Incident(
        title="Server Down",
        description="Primary web node web-prod-01 failed health probes and stopped responding on port 443.",
        source="docker_monitor",
        category="INFRASTRUCTURE",
        severity="CRITICAL",
        original_severity="CRITICAL",
        effective_severity="CRITICAL",
        is_seeded=1,
        status="AWAITING_APPROVAL",
        root_cause="Nginx reverse proxy container exited with status 137 (OOMKilled).",
        recommended_action="Execute controlled server container restart (SYS-001) and verify /health.",
        created_at=now - timedelta(hours=1, minutes=20),
        updated_at=now - timedelta(hours=1, minutes=15),
    )

    # 2. High CPU Usage – HIGH (RESOLVED)
    inc2 = Incident(
        title="High CPU Usage",
        description="Worker node compute-02 sustained 96% CPU utilization for over 10 minutes.",
        source="psutil_agent",
        category="COMPUTE",
        severity="HIGH",
        status="RESOLVED",
        root_cause="Runaway analytics worker thread stuck in tight retry loop.",
        recommended_action="Run CPU diagnostics and recycle offending worker (CPU-001).",
        created_at=now - timedelta(days=1, hours=4),
        updated_at=now - timedelta(days=1, hours=3, minutes=48),
        resolved_at=now - timedelta(days=1, hours=3, minutes=48),
    )

    # 3. Database Connection Failure – HIGH (AWAITING_APPROVAL)
    inc3 = Incident(
        title="Database Connection Failure",
        description="Application API returning HTTP 500: Connection refused to PostgreSQL primary.",
        source="app_health_probe",
        category="DATABASE",
        severity="HIGH",
        status="AWAITING_APPROVAL",
        root_cause="Database service unavailable due to exhausted connection pool and stale locks.",
        recommended_action="Restart database service and verify connection pool readiness (DB-001).",
        created_at=now - timedelta(minutes=45),
        updated_at=now - timedelta(minutes=40),
    )

    # 4. Memory Usage Warning – MEDIUM (RESOLVED)
    inc4 = Incident(
        title="Memory Usage Warning",
        description="Cache node redis-01 reached 88% memory utilization.",
        source="psutil_agent",
        category="MEMORY",
        severity="MEDIUM",
        status="RESOLVED",
        root_cause="Uncollected session cache keys accumulated after traffic spike.",
        recommended_action="Flush non-critical cache buffers and verify RAM stabilizes (MEM-001).",
        created_at=now - timedelta(days=2, hours=2),
        updated_at=now - timedelta(days=2, hours=1, minutes=50),
        resolved_at=now - timedelta(days=2, hours=1, minutes=50),
    )

    # 5. Application Service Failure – CRITICAL (FAILED execution -> escalated)
    inc5 = Incident(
        title="Application Service Failure",
        description="Payment microservice container crashed repeatedly with CrashLoopBackOff.",
        source="docker_monitor",
        category="APPLICATION",
        severity="CRITICAL",
        status="FAILED",
        root_cause="Missing TLS certificate volume mount caused startup panic.",
        recommended_action="Restart application container and run smoke verification (APP-001).",
        created_at=now - timedelta(days=1, hours=9),
        updated_at=now - timedelta(days=1, hours=8, minutes=45),
    )

    db.add_all([inc1, inc2, inc3, inc4, inc5])
    db.flush()

    # Tickets
    tickets = [
        Ticket(
            incident_id=inc1.id,
            title=f"[INC-{inc1.id}] {inc1.title}",
            description=inc1.description,
            priority="CRITICAL",
            status="AWAITING_APPROVAL",
            assigned_to="On-Call SRE",
            created_at=inc1.created_at,
            updated_at=inc1.updated_at,
        ),
        Ticket(
            incident_id=inc2.id,
            title=f"[INC-{inc2.id}] {inc2.title}",
            description=inc2.description,
            priority="HIGH",
            status="RESOLVED",
            assigned_to="Autonomous Triage Agent",
            created_at=inc2.created_at,
            updated_at=inc2.updated_at,
        ),
        Ticket(
            incident_id=inc3.id,
            title=f"[INC-{inc3.id}] {inc3.title}",
            description=inc3.description,
            priority="HIGH",
            status="AWAITING_APPROVAL",
            assigned_to="Database Admin",
            created_at=inc3.created_at,
            updated_at=inc3.updated_at,
        ),
        Ticket(
            incident_id=inc4.id,
            title=f"[INC-{inc4.id}] {inc4.title}",
            description=inc4.description,
            priority="MEDIUM",
            status="RESOLVED",
            assigned_to="Autonomous Triage Agent",
            created_at=inc4.created_at,
            updated_at=inc4.updated_at,
        ),
        Ticket(
            incident_id=inc5.id,
            title=f"[INC-{inc5.id}] {inc5.title}",
            description=inc5.description,
            priority="CRITICAL",
            status="IN_PROGRESS",
            assigned_to="Platform Engineering",
            created_at=inc5.created_at,
            updated_at=inc5.updated_at,
        ),
    ]
    db.add_all(tickets)

    # Executions
    exec1 = Execution(
        incident_id=inc1.id,
        runbook_name="Controlled Server Recovery",
        command="SYS-001",
        execution_mode="seeded",
        is_seeded=1,
        execution_status="AWAITING_APPROVAL",
        output="Pending administrator approval before container restart.",
    )
    exec2 = Execution(
        incident_id=inc2.id,
        runbook_name="High CPU Process Mitigation",
        command="CPU-001",
        execution_status="SUCCESS",
        output="[SEEDED DEMO] Recycled runaway worker PID 4821; CPU dropped from 96% to 24%.",
        started_at=inc2.created_at + timedelta(minutes=2),
        completed_at=inc2.resolved_at,
    )
    exec3 = Execution(
        incident_id=inc3.id,
        runbook_name="Database Service Restart & Verification",
        command="DB-001",
        execution_status="AWAITING_APPROVAL",
        output="Pending administrator approval before database service restart.",
    )
    exec4 = Execution(
        incident_id=inc4.id,
        runbook_name="Memory Cache Flush & Diagnostics",
        command="MEM-001",
        execution_status="SUCCESS",
        output="[SEEDED DEMO] Flushed expired cache keys; memory utilization stabilized at 52%.",
        started_at=inc4.created_at + timedelta(minutes=1),
        completed_at=inc4.resolved_at,
    )
    exec5 = Execution(
        incident_id=inc5.id,
        runbook_name="Application Service Container Restart",
        command="APP-001",
        execution_status="FAILED",
        output="[SEEDED DEMO] Container restart failed: /etc/certs/tls.pem not found.",
        started_at=inc5.created_at + timedelta(minutes=5),
        completed_at=inc5.updated_at,
    )
    db.add_all([exec1, exec2, exec3, exec4, exec5])
    db.flush()

    # Approvals
    approvals = [
        Approval(
            incident_id=inc1.id,
            execution_id=exec1.id,
            requested_action="SYS-001: Controlled Server Recovery",
            risk_level="HIGH",
            approval_status="PENDING",
            is_seeded=1,
            created_at=inc1.created_at + timedelta(minutes=5),
        ),
        Approval(
            incident_id=inc3.id,
            execution_id=exec3.id,
            requested_action="DB-001: Database Service Restart & Verification",
            risk_level="HIGH",
            approval_status="PENDING",
            is_seeded=1,
            created_at=inc3.created_at + timedelta(minutes=3),
        ),
        Approval(
            incident_id=inc5.id,
            execution_id=exec5.id,
            requested_action="APP-001: Application Service Container Restart",
            risk_level="CRITICAL",
            approval_status="APPROVED",
            approved_by="sre_admin",
            created_at=inc5.created_at + timedelta(minutes=2),
            approved_at=inc5.created_at + timedelta(minutes=4),
        ),
    ]
    db.add_all(approvals)

    # Audit Logs
    audit_logs = [
        AuditLog(
            incident_id=inc1.id,
            action="INCIDENT_CREATED",
            actor="docker_monitor",
            details="Server Down detected on web-prod-01",
            timestamp=inc1.created_at,
        ),
        AuditLog(
            incident_id=inc1.id,
            action="APPROVAL_REQUESTED",
            actor="system",
            details="Requested admin approval for SYS-001 (risk=HIGH)",
            timestamp=inc1.created_at + timedelta(minutes=5),
        ),
        AuditLog(
            incident_id=inc2.id,
            action="EXECUTION_SUCCEEDED",
            actor="execution_engine",
            details="CPU-001 resolved high CPU incident",
            timestamp=inc2.resolved_at,
        ),
        AuditLog(
            incident_id=inc3.id,
            action="APPROVAL_REQUESTED",
            actor="system",
            details="Requested admin approval for DB-001 (risk=HIGH)",
            timestamp=inc3.created_at + timedelta(minutes=3),
        ),
        AuditLog(
            incident_id=inc4.id,
            action="EXECUTION_SUCCEEDED",
            actor="execution_engine",
            details="MEM-001 flushed cache and resolved memory warning",
            timestamp=inc4.resolved_at,
        ),
        AuditLog(
            incident_id=inc5.id,
            action="EXECUTION_FAILED",
            actor="execution_engine",
            details="APP-001 failed due to missing TLS mount; incident escalated",
            timestamp=inc5.updated_at,
        ),
    ]
    db.add_all(audit_logs)
    db.commit()
    return True


if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        seeded = seed_demo_data(session)
        print("Demo data seeded successfully." if seeded else "Database already contains data; skipped seeding.")
    finally:
        session.close()
