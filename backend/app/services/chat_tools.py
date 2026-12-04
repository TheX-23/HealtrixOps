"""Read-only infrastructure tools and log redaction for Healtrix AI Copilot."""

import json
import re
import time
from typing import Any, Dict, List, Optional
import psutil
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.execution import Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.services import analytics_service, approval_service, runbook_integration_service

_REDACT_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|token|secret|password|passwd|authorization)\s*[:=]\s*['\"]?[^\s'\"]+['\"]?"), r"\1=[REDACTED]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED]"),
    (re.compile(r"(gsk_|AIza)[A-Za-z0-9_\-]{12,}"), "[REDACTED_KEY]"),
]


def redact_sensitive(text_val: Optional[str]) -> str:
    """Redact credentials, tokens, and API keys from logs before sending to external LLMs."""
    if not text_val:
        return ""
    cleaned = text_val
    for pattern, repl in _REDACT_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_system_metrics",
            "description": "Get live CPU, RAM, disk utilization, and system uptime.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_health",
            "description": "Get backend and database health status.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_incidents",
            "description": "List recent IT incidents, optionally filtered by status or severity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "description": "e.g. DETECTED, PENDING_APPROVAL, RESOLVED"},
                    "severity": {"type": "string", "description": "CRITICAL, HIGH, MEDIUM, or LOW"},
                    "limit": {"type": "integer", "description": "Max items to return (default 10)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_incident_details",
            "description": "Get full details, root cause analysis, and redacted monitoring evidence for a specific incident ID.",
            "parameters": {
                "type": "object",
                "properties": {"incident_id": {"type": "integer"}},
                "required": ["incident_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_runbooks",
            "description": "List all available automated remediation runbooks.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_executions",
            "description": "List recent runbook execution history.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_pending_approvals",
            "description": "List pending human-in-the-loop approval requests.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tickets",
            "description": "List ITSM tickets.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_analytics_overview",
            "description": "Get incident counts by severity, resolved count, and pending approvals.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def execute_tool(name: str, args: Dict[str, Any], db: Session) -> str:
    """Execute a read-only infrastructure tool and return JSON string."""
    try:
        if name == "get_system_metrics":
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            return json.dumps({
                "cpu_percent": psutil.cpu_percent(interval=0.1),
                "memory_percent": mem.percent,
                "disk_percent": disk.percent,
                "uptime_seconds": int(time.time() - psutil.boot_time()),
            })

        if name == "get_system_health":
            db_ok = True
            try:
                db.execute(text("SELECT 1"))
            except Exception:
                db_ok = False
            return json.dumps({"backend": "healthy", "database": "connected" if db_ok else "disconnected"})

        if name == "list_incidents":
            q = db.query(Incident).order_by(Incident.id.desc())
            if args.get("status"):
                q = q.filter(Incident.status == args["status"])
            if args.get("severity"):
                q = q.filter(Incident.severity == args["severity"])
            limit = min(int(args.get("limit") or 10), 25)
            rows = q.limit(limit).all()
            return json.dumps([
                {
                    "id": r.id,
                    "title": r.title,
                    "severity": r.severity,
                    "status": r.status,
                    "category": r.category,
                    "source": r.source,
                    "recommended_runbook_id": r.recommended_runbook_id,
                }
                for r in rows
            ])

        if name == "get_incident_details":
            inc_id = int(args["incident_id"])
            r = db.query(Incident).filter(Incident.id == inc_id).first()
            if not r:
                return json.dumps({"error": f"Incident {inc_id} not found"})
            metadata = json.loads(r.analysis_json or "{}")
            return json.dumps({
                "id": r.id,
                "title": r.title,
                "description": redact_sensitive(r.description),
                "severity": r.severity,
                "status": r.status,
                "category": r.category,
                "root_cause": redact_sensitive(r.root_cause),
                "recommended_action": r.recommended_action,
                "recommended_runbook_id": r.recommended_runbook_id,
                "risk_level": metadata.get("risk_level"),
                "requires_approval": metadata.get("requires_approval"),
                "monitoring_evidence": redact_sensitive(r.evidence_json)[:1500],
            })

        if name == "list_runbooks":
            rbs = runbook_integration_service.list_runbooks()
            return json.dumps([runbook.model_dump(mode="json") for runbook in rbs])

        if name == "list_executions":
            rows = db.query(Execution).order_by(Execution.id.desc()).limit(10).all()
            return json.dumps([
                {
                    "id": e.id,
                    "incident_id": e.incident_id,
                    "runbook_id": e.runbook_id,
                    "status": e.execution_status,
                    "verification_status": e.verification_status,
                    "started_at": e.started_at.isoformat() if e.started_at else None,
                }
                for e in rows
            ])

        if name == "list_pending_approvals":
            pending = approval_service.list_approvals(db, status_filter="PENDING")
            return json.dumps([
                {
                    "id": a.id,
                    "incident_id": a.incident_id,
                    "runbook_id": a.runbook_id,
                    "status": a.approval_status,
                    "risk_level": getattr(a, "risk_level", None),
                }
                for a in pending
            ])

        if name == "list_tickets":
            rows = db.query(Ticket).order_by(Ticket.id.desc()).limit(10).all()
            return json.dumps([
                {"id": t.id, "incident_id": t.incident_id, "title": t.title, "status": t.status}
                for t in rows
            ])

        if name == "get_analytics_overview":
            return json.dumps(analytics_service.get_overview(db))

        return json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as exc:
        return json.dumps({"error": str(exc)})
