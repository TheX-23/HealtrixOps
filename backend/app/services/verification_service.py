"""Independent post-recovery verification service (Phase 7)."""

import asyncio
from datetime import datetime, timezone
import json
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.execution import Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.models.verification import VerificationRecord
from app.schemas.execution import RunbookInfo
from app.services.target_registry import demo_env, target_registry
from app.websocket.manager import manager


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VerificationService:
    """
    Independently observes target health after remediation execution.
    Only real, non-mock, non-dry-run executions with sustained healthy samples
    may mark an incident RESOLVED.
    """

    def _collect_target_sample(self, procedure: str, target_id: str) -> Optional[float]:
        trusted = target_registry.get_target(target_id)
        if not trusted or trusted.classification != "demo":
            return None

        if procedure == "http_health_probe":
            if target_id not in demo_env.service_healthy:
                return None
            return 1.0 if demo_env.service_healthy[target_id] else 0.0

        if procedure == "metric_threshold_check":
            if target_id in demo_env.cache_memory_percent:
                return demo_env.cache_memory_percent[target_id]
            if target_id in demo_env.worker_cpu_percent:
                return demo_env.worker_cpu_percent[target_id]
            return None

        if procedure == "db_readiness_probe":
            if target_id not in demo_env.db_ready:
                return None
            return 1.0 if demo_env.db_ready[target_id] else 0.0

        if procedure == "demo_storage_check":
            if target_id in demo_env.storage_usage_percent:
                return demo_env.storage_usage_percent[target_id]
            return None

        if procedure == "port_reachability_probe":
            if target_id in demo_env.service_healthy:
                return 1.0 if demo_env.service_healthy[target_id] else 0.0
            if target_id in demo_env.db_ready:
                return 1.0 if demo_env.db_ready[target_id] else 0.0
            return None

        return None

    def _evaluate_condition(self, value: float, operator: Optional[str], expected: Any) -> bool:
        if expected is None:
            return False
        exp = float(expected)
        if operator == "lt":
            return value < exp
        if operator == "lte":
            return value <= exp
        if operator == "gt":
            return value > exp
        if operator == "gte":
            return value >= exp
        return value == exp

    async def verify_execution(
        self,
        db: Session,
        execution: Execution,
        incident: Incident,
        runbook: RunbookInfo,
    ) -> VerificationRecord:
        """Run independent post-recovery verification and update incident/ticket atomically."""
        start = time.perf_counter()
        target_id = execution.target_id or ""
        spec = runbook.verification

        record = VerificationRecord(
            execution_id=execution.id,
            incident_id=incident.id,
            target_id=target_id,
            runbook_id=runbook.id,
            runbook_version=runbook.version,
            procedure=spec.procedure,
            status="IN_PROGRESS",
            pre_evidence_json=incident.evidence_json,
            required_samples=spec.required_samples,
            started_at=_utcnow(),
        )
        db.add(record)
        execution.verification_status = "IN_PROGRESS"
        db.commit()
        db.refresh(record)

        # Mock / dry-run / diagnostic-only executions cannot produce verified recovery
        if execution.execution_mode in ("mock", "dry_run", "seeded") or runbook.action_kind == "diagnostic":
            status_val = "DIAGNOSTIC_ONLY" if runbook.action_kind == "diagnostic" else "SIMULATION_ONLY"
            record.status = status_val
            record.failure_reason = (
                "Diagnostic-only action does not constitute verified recovery."
                if runbook.action_kind == "diagnostic"
                else f"Execution mode '{execution.execution_mode}' cannot verify real recovery."
            )
            record.completed_at = _utcnow()
            record.duration_ms = max(1, int((time.perf_counter() - start) * 1000))
            execution.verification_status = status_val
            incident.status = "AWAITING_VERIFICATION"
            db.add(
                AuditLog(
                    incident_id=incident.id,
                    action=f"VERIFICATION_{status_val}",
                    actor="verification_service",
                    details=record.failure_reason,
                )
            )
            db.commit()
            db.refresh(record)
            return record

        samples: List[Dict[str, Any]] = []
        all_passed = True
        failure_reason: Optional[str] = None

        try:
            for idx in range(max(1, spec.required_samples)):
                if (time.perf_counter() - start) > float(spec.timeout_seconds):
                    all_passed = False
                    failure_reason = "VERIFICATION_TIMEOUT"
                    record.status = "TIMEOUT"
                    break

                val = self._collect_target_sample(spec.procedure, target_id)
                if val is None:
                    all_passed = False
                    failure_reason = f"Verification metric unavailable for target '{target_id}'."
                    record.status = "UNAVAILABLE"
                    break

                passed = self._evaluate_condition(val, spec.operator, spec.expected_value)
                samples.append(
                    {
                        "sample_index": idx + 1,
                        "metric": spec.target_metric,
                        "value": val,
                        "passed": passed,
                        "timestamp": _utcnow().isoformat(),
                    }
                )
                if not passed:
                    all_passed = False
                    failure_reason = (
                        f"Sample {idx + 1} failed: {spec.target_metric}={val} "
                        f"(expected {spec.expected_condition})"
                    )
                    record.status = "FAILED"
                    break

                if idx + 1 < spec.required_samples:
                    await asyncio.sleep(max(0.01, float(spec.sampling_interval_seconds)))

            # Enforce full observation_duration_seconds window with a final confirmatory sample
            remaining = float(spec.observation_duration_seconds) - (time.perf_counter() - start)
            if all_passed and remaining > 0:
                await asyncio.sleep(remaining)
                val = self._collect_target_sample(spec.procedure, target_id)
                if val is None or not self._evaluate_condition(val, spec.operator, spec.expected_value):
                    all_passed = False
                    failure_reason = f"Sustained observation check failed at end of {spec.observation_duration_seconds}s window."
                    record.status = "FAILED"
                else:
                    samples.append(
                        {
                            "sample_index": len(samples) + 1,
                            "metric": spec.target_metric,
                            "value": val,
                            "passed": True,
                            "timestamp": _utcnow().isoformat(),
                        }
                    )
        except Exception as exc:
            all_passed = False
            failure_reason = f"Verification error: {type(exc).__name__}"
            record.status = "FAILED"

        record.post_observations_json = json.dumps(samples)
        record.samples_collected = len(samples)
        record.duration_ms = max(1, int((time.perf_counter() - start) * 1000))
        record.completed_at = _utcnow()

        if all_passed and len(samples) >= max(1, spec.required_samples):
            record.status = "VERIFIED_RECOVERY"
            execution.verification_status = "VERIFIED_RECOVERY"
            incident.status = "RESOLVED"
            incident.resolved_at = _utcnow()
            for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                if ticket.status != "CLOSED":
                    ticket.status = "RESOLVED"
                    ticket.resolution_summary = (
                        f"Verified recovery via {runbook.id} v{runbook.version} "
                        f"({spec.procedure}, {len(samples)}/{spec.required_samples} samples passed)."
                    )
            db.add(
                AuditLog(
                    incident_id=incident.id,
                    action="RECOVERY_VERIFIED",
                    actor="verification_service",
                    details=(
                        f"Verification #{record.id} passed ({spec.procedure}, "
                        f"{len(samples)} samples) for target '{target_id}'."
                    ),
                )
            )
            db.commit()
            db.refresh(record)
            await manager.broadcast(
                "incident_resolved",
                {
                    "incident_id": incident.id,
                    "status": incident.status,
                    "verification_id": record.id,
                    "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
                },
            )
        else:
            if record.status == "IN_PROGRESS":
                record.status = "FAILED"
            record.failure_reason = failure_reason or "Verification condition not met."
            execution.verification_status = record.status
            incident.status = "FAILED"
            for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                if ticket.status not in ("RESOLVED", "CLOSED"):
                    ticket.status = "IN_PROGRESS"
                    ticket.escalation_reason = record.failure_reason
            db.add(
                AuditLog(
                    incident_id=incident.id,
                    action="VERIFICATION_FAILED",
                    actor="verification_service",
                    details=f"Verification #{record.id} {record.status}: {record.failure_reason}",
                )
            )
            db.commit()
            db.refresh(record)

        return record


verification_service = VerificationService()
