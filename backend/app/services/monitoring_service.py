"""Infrastructure metric collection, threshold evaluation, deduplication, and background loop.

Note on deployment topology:
The background monitoring loop runs inside a single FastAPI worker process and maintains
in-memory consecutive-violation streaks. In multi-worker deployments, run a dedicated
monitoring worker or single-worker scheduler so streaks and collection intervals are not duplicated.
"""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
import time
from typing import Any, Dict, List, Optional
import httpx
import psutil
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.audit import AuditLog
from app.models.incident import Incident
from app.schemas.incident import IncidentCreate
from app.services.incident_service import incident_service
from app.utils.logger import logger

SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _collect_host_metrics_sync() -> Dict[str, Any]:
    """Collect host metrics via psutil synchronously (executed off the event loop)."""
    now_iso = _utcnow().isoformat()
    observations: List[Dict[str, Any]] = []
    flat: Dict[str, Any] = {
        "collected_at": now_iso,
        "scope": settings.MONITORING_SCOPE,
        "disk_filesystem": settings.MONITORING_FILESYSTEM,
        "collection_status": "ok",
    }

    # CPU
    try:
        cpu_percent = round(float(psutil.cpu_percent(interval=0.1)), 2)
        flat["cpu_usage_percent"] = cpu_percent
        flat["cpu_logical_cores"] = psutil.cpu_count()
        observations.append(
            {
                "metric_name": "cpu_usage_percent",
                "observed_value": cpu_percent,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": "ok",
            }
        )
    except Exception as exc:
        flat["cpu_usage_percent"] = None
        flat["collection_status"] = "partial"
        observations.append(
            {
                "metric_name": "cpu_usage_percent",
                "observed_value": None,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": f"error: {type(exc).__name__}",
            }
        )

    # Memory
    try:
        memory = psutil.virtual_memory()
        mem_percent = round(float(memory.percent), 2)
        flat["memory_usage_percent"] = mem_percent
        flat["memory_used_mb"] = round(memory.used / (1024 * 1024), 2)
        flat["memory_available_mb"] = round(memory.available / (1024 * 1024), 2)
        flat["memory_total_mb"] = round(memory.total / (1024 * 1024), 2)
        observations.append(
            {
                "metric_name": "memory_usage_percent",
                "observed_value": mem_percent,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": "ok",
            }
        )
    except Exception as exc:
        flat["memory_usage_percent"] = None
        flat["collection_status"] = "partial"
        observations.append(
            {
                "metric_name": "memory_usage_percent",
                "observed_value": None,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": f"error: {type(exc).__name__}",
            }
        )

    # Disk
    try:
        disk = psutil.disk_usage(settings.MONITORING_FILESYSTEM)
        disk_percent = round(float(disk.percent), 2)
        flat["disk_usage_percent"] = disk_percent
        flat["disk_used_gb"] = round(disk.used / (1024 * 1024 * 1024), 2)
        flat["disk_available_gb"] = round(disk.free / (1024 * 1024 * 1024), 2)
        flat["disk_total_gb"] = round(disk.total / (1024 * 1024 * 1024), 2)
        observations.append(
            {
                "metric_name": "disk_usage_percent",
                "observed_value": disk_percent,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": "ok",
            }
        )
    except Exception as exc:
        flat["disk_usage_percent"] = None
        flat["collection_status"] = "partial"
        observations.append(
            {
                "metric_name": "disk_usage_percent",
                "observed_value": None,
                "unit": "%",
                "timestamp": now_iso,
                "source": "host",
                "status": f"error: {type(exc).__name__}",
            }
        )

    # Uptime & Process health
    try:
        boot_time = psutil.boot_time()
        uptime_seconds = max(0, int(time.time() - boot_time))
        flat["boot_time"] = datetime.fromtimestamp(boot_time, timezone.utc).isoformat()
        proc = psutil.Process(os.getpid())
        proc_rss_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
        flat["system_uptime_seconds"] = uptime_seconds
        flat["process_rss_mb"] = proc_rss_mb
        flat["process_status"] = proc.status()
        observations.append(
            {
                "metric_name": "system_uptime_seconds",
                "observed_value": uptime_seconds,
                "unit": "s",
                "timestamp": now_iso,
                "source": "host",
                "status": "ok",
            }
        )
        observations.append(
            {
                "metric_name": "process_rss_mb",
                "observed_value": proc_rss_mb,
                "unit": "MB",
                "timestamp": now_iso,
                "source": "backend_process",
                "status": "ok",
            }
        )
    except Exception as exc:
        flat["system_uptime_seconds"] = None
        flat["collection_status"] = "partial"
        observations.append(
            {
                "metric_name": "system_uptime_seconds",
                "observed_value": None,
                "unit": "s",
                "timestamp": now_iso,
                "source": "host",
                "status": f"error: {type(exc).__name__}",
            }
        )

    flat["observations"] = observations
    return flat


class MonitoringService:
    """Collects metrics, evaluates thresholds with hysteresis/cooldown, and deduplicates incidents."""

    def __init__(self) -> None:
        self._latest_host_sample: Optional[Dict[str, Any]] = None
        self._host_sample_lock: Optional[asyncio.Lock] = None
        self._host_sample_at = 0.0
        self._task: Optional[asyncio.Task] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._creation_lock: Optional[asyncio.Lock] = None
        self._ai_semaphore: Optional[asyncio.Semaphore] = None
        self._bg_tasks: set[asyncio.Task] = set()
        self._violation_streaks: Dict[str, int] = {}
        self.last_collection_at: Optional[str] = None
        self.last_collection_error: Optional[str] = None
        self.total_collections: int = 0
        self.total_incidents_created: int = 0
        self.total_deduplicated: int = 0

    def reset_runtime_state(self) -> None:
        """Reset in-memory streaks and counters (primarily for deterministic tests)."""
        self._latest_host_sample = None
        self._host_sample_lock = None
        self._violation_streaks.clear()
        self.last_collection_at = None
        self.last_collection_error = None
        self.total_collections = 0
        self.total_incidents_created = 0
        self.total_deduplicated = 0

    def _ensure_async_primitives(self) -> None:
        if self._creation_lock is None:
            self._creation_lock = asyncio.Lock()
        if self._ai_semaphore is None:
            self._ai_semaphore = asyncio.Semaphore(2)

    async def collect_metrics(self) -> Dict[str, Any]:
        """Collect host metrics off the event loop and probe configured service targets."""
        if self._host_sample_lock is None:
            self._host_sample_lock = asyncio.Lock()
        async with self._host_sample_lock:
            if self._latest_host_sample is None or time.monotonic() - self._host_sample_at >= 1:
                self._latest_host_sample = await asyncio.to_thread(_collect_host_metrics_sync)
                self._host_sample_at = time.monotonic()
            data = {**self._latest_host_sample, "observations": list(self._latest_host_sample["observations"])}
        services: List[Dict[str, Any]] = []
        now_iso = data["collected_at"]

        targets = settings.MONITORING_TARGETS
        if targets:
            async with httpx.AsyncClient(timeout=2.5) as client:
                for target_url in targets:
                    try:
                        resp = await client.get(target_url)
                        healthy = 200 <= resp.status_code < 400
                        services.append(
                            {
                                "target": target_url,
                                "healthy": healthy,
                                "status_code": resp.status_code,
                                "status": "ok" if healthy else "unhealthy",
                            }
                        )
                        data["observations"].append(
                            {
                                "metric_name": "service_health",
                                "observed_value": 1.0 if healthy else 0.0,
                                "unit": "bool",
                                "timestamp": now_iso,
                                "source": target_url,
                                "status": "ok" if healthy else f"http_{resp.status_code}",
                            }
                        )
                    except Exception as exc:
                        services.append(
                            {
                                "target": target_url,
                                "healthy": False,
                                "status_code": None,
                                "status": f"error: {type(exc).__name__}",
                            }
                        )
                        data["observations"].append(
                            {
                                "metric_name": "service_health",
                                "observed_value": 0.0,
                                "unit": "bool",
                                "timestamp": now_iso,
                                "source": target_url,
                                "status": f"error: {type(exc).__name__}",
                            }
                        )

        data["services"] = services
        return data

    def _threshold_for_metric(self, metric_name: str) -> Optional[Dict[str, Any]]:
        if metric_name == "cpu_usage_percent":
            return {
                "warning": settings.MONITORING_CPU_WARNING,
                "critical": settings.MONITORING_CPU_CRITICAL,
                "category": "COMPUTE",
                "title": "Sustained High CPU Utilization",
            }
        if metric_name == "memory_usage_percent":
            return {
                "warning": settings.MONITORING_MEMORY_WARNING,
                "critical": settings.MONITORING_MEMORY_CRITICAL,
                "category": "MEMORY",
                "title": "Sustained High Memory Utilization",
            }
        if metric_name == "disk_usage_percent":
            return {
                "warning": settings.MONITORING_DISK_WARNING,
                "critical": settings.MONITORING_DISK_CRITICAL,
                "category": "STORAGE",
                "title": "Disk Space Threshold Exceeded",
            }
        if metric_name == "service_health":
            return {
                "warning": 0.5,
                "critical": 0.5,
                "category": "INFRASTRUCTURE",
                "title": "Service Health Probe Failure",
                "below_is_violation": True,
            }
        return None

    async def _dispatch_ai_bounded(self, incident_id: int, logs: str, metrics: Dict[str, Any]) -> None:
        self._ensure_async_primitives()
        assert self._ai_semaphore is not None
        async with self._ai_semaphore:
            db = SessionLocal()
            try:
                inc = db.query(Incident).filter(Incident.id == incident_id).first()
                if inc and inc.status == "DETECTED":
                    await incident_service.run_ai_analysis(
                        db=db, incident=inc, logs=logs, metrics=metrics
                    )
            except Exception as exc:
                logger.warning(
                    "Background AI analysis dispatch failed",
                    extra={"extra_data": {"incident_id": incident_id, "error": type(exc).__name__}},
                )
            finally:
                db.close()

    def _schedule_ai_dispatch(self, incident_id: int, logs: str, metrics: Dict[str, Any]) -> None:
        task = asyncio.create_task(self._dispatch_ai_bounded(incident_id, logs, metrics))
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    async def process_observations(
        self,
        db: Session,
        observations: List[Dict[str, Any]],
        dispatch_ai: bool = True,
    ) -> Dict[str, Any]:
        """Evaluate structured observations against thresholds and create/deduplicate incidents."""
        self._ensure_async_primitives()
        assert self._creation_lock is not None

        created_ids: List[int] = []
        deduplicated_ids: List[int] = []
        recovered_keys: List[str] = []

        for obs in observations:
            metric_name = str(obs.get("metric_name") or "")
            value = obs.get("observed_value")
            status_str = str(obs.get("status") or "ok")
            source = str(obs.get("source") or "host")

            # Gracefully skip unavailable/failed metric observations without fabricating values
            if value is None or (status_str.startswith("error:") and metric_name != "service_health"):
                continue

            policy = self._threshold_for_metric(metric_name)
            if not policy:
                continue

            below_violates = bool(policy.get("below_is_violation", False))
            streak_key = f"{source}:{metric_name}"
            fingerprint = f"{source}:{metric_name}:{policy['category']}:threshold_violation"

            if below_violates:
                violated = float(value) < policy["warning"]
                recovered = float(value) >= 1.0
                severity = "CRITICAL" if violated else "LOW"
                threshold_val = policy["critical"]
            else:
                violated = float(value) >= policy["warning"]
                recovered = float(value) <= (policy["warning"] - settings.MONITORING_HYSTERESIS_MARGIN)
                severity = "CRITICAL" if float(value) >= policy["critical"] else "HIGH"
                threshold_val = policy["critical"] if severity == "CRITICAL" else policy["warning"]

            if violated:
                self._violation_streaks[streak_key] = self._violation_streaks.get(streak_key, 0) + 1
                if self._violation_streaks[streak_key] < settings.MONITORING_CONSECUTIVE_VIOLATIONS:
                    continue

                now = _utcnow()
                evidence_entry = {
                    "metric_name": metric_name,
                    "observed_value": value,
                    "threshold": threshold_val,
                    "source": source,
                    "timestamp": obs.get("timestamp") or now.isoformat(),
                    "streak": self._violation_streaks[streak_key],
                    "status": status_str,
                }

                async with self._creation_lock:
                    cooldown_cutoff = now - timedelta(seconds=settings.MONITORING_COOLDOWN_SECONDS)
                    existing = (
                        db.query(Incident)
                        .filter(Incident.fingerprint == fingerprint, Incident.status != "RESOLVED")
                        .order_by(Incident.created_at.desc())
                        .first()
                    )
                    if not existing:
                        existing = (
                            db.query(Incident)
                            .filter(
                                Incident.fingerprint == fingerprint,
                                Incident.last_seen_at >= cooldown_cutoff,
                            )
                            .order_by(Incident.created_at.desc())
                            .first()
                        )

                    if existing:
                        existing.occurrence_count = (existing.occurrence_count or 1) + 1
                        existing.last_seen_at = now
                        prev_evidence = []
                        if existing.evidence_json:
                            try:
                                prev_evidence = json.loads(existing.evidence_json)
                            except json.JSONDecodeError:
                                prev_evidence = []
                        prev_evidence.append(evidence_entry)
                        existing.evidence_json = json.dumps(prev_evidence[-20:])

                        if SEVERITY_RANK.get(severity, 0) > SEVERITY_RANK.get(existing.severity, 0):
                            existing.severity = severity

                        db.add(
                            AuditLog(
                                incident_id=existing.id,
                                action="INCIDENT_DEDUPLICATED",
                                actor="monitoring_service",
                                details=(
                                    f"Repeated violation for {fingerprint}: value={value}, "
                                    f"threshold={threshold_val}, occurrences={existing.occurrence_count}"
                                ),
                            )
                        )
                        db.commit()
                        self.total_deduplicated += 1
                        deduplicated_ids.append(existing.id)
                        continue

                    description = (
                        f"Sustained {metric_name} violation on '{source}': observed {value} "
                        f"(threshold {threshold_val}, consecutive samples={self._violation_streaks[streak_key]})."
                    )
                    incident = await incident_service.create_incident(
                        db,
                        IncidentCreate(
                            title=f"{policy['title']} ({source})",
                            description=description,
                            source="monitoring_service",
                            category=policy["category"],
                            severity=severity,
                            logs=f"metric={metric_name} value={value} threshold={threshold_val} status={status_str}",
                            metrics={metric_name: value, "threshold": threshold_val, "source": source},
                            auto_analyze=False,
                        ),
                        actor="monitoring_service",
                    )
                    incident.fingerprint = fingerprint
                    incident.monitored_target = source
                    incident.occurrence_count = 1
                    incident.first_seen_at = now
                    incident.last_seen_at = now
                    incident.evidence_json = json.dumps([evidence_entry])
                    db.commit()
                    db.refresh(incident)

                    self.total_incidents_created += 1
                    created_ids.append(incident.id)

                    if dispatch_ai:
                        self._schedule_ai_dispatch(
                            incident.id,
                            logs=f"metric={metric_name} value={value} threshold={threshold_val}",
                            metrics={metric_name: value, "threshold": threshold_val, "source": source},
                        )

            elif recovered:
                self._violation_streaks[streak_key] = 0
                active = (
                    db.query(Incident)
                    .filter(Incident.fingerprint == fingerprint, Incident.status != "RESOLVED")
                    .order_by(Incident.created_at.desc())
                    .first()
                )
                if active:
                    # Record recovery observation only; never bypass independent recovery verification.
                    db.add(
                        AuditLog(
                            incident_id=active.id,
                            action="METRIC_RECOVERY_OBSERVED",
                            actor="monitoring_service",
                            details=(
                                f"Metric {metric_name} on '{source}' returned to normal band ({value}); "
                                "incident remains unresolved pending verification"
                            ),
                        )
                    )
                    db.commit()
                    recovered_keys.append(streak_key)

        return {
            "created_incident_ids": created_ids,
            "deduplicated_incident_ids": deduplicated_ids,
            "recovered_metrics": recovered_keys,
        }

    async def ingest_external_event(
        self, db: Session, payload: Any, actor: str
    ) -> Dict[str, Any]:
        """Ingest an authenticated external monitoring event with deduplication."""
        now = _utcnow()
        metric_name = payload.metric_name or payload.event_type or "external_event"
        fingerprint = f"{payload.source}:{metric_name}:external_alert"

        existing = (
            db.query(Incident)
            .filter(Incident.fingerprint == fingerprint, Incident.status != "RESOLVED")
            .order_by(Incident.created_at.desc())
            .first()
        )
        if existing:
            existing.occurrence_count = (existing.occurrence_count or 1) + 1
            existing.last_seen_at = now
            if SEVERITY_RANK.get(payload.severity, 0) > SEVERITY_RANK.get(existing.severity, 0):
                existing.severity = payload.severity
            db.add(
                AuditLog(
                    incident_id=existing.id,
                    action="INCIDENT_DEDUPLICATED",
                    actor=actor,
                    details=(
                        f"External monitoring alert deduplicated for {fingerprint} "
                        f"(occurrences={existing.occurrence_count})"
                    ),
                )
            )
            db.commit()
            db.refresh(existing)
            self.total_deduplicated += 1
            return {"incident": existing, "deduplicated": True}

        incident = await incident_service.create_incident(
            db,
            IncidentCreate(
                title=payload.title,
                description=payload.description,
                source=payload.source,
                severity=payload.severity,
                logs=payload.logs,
                metrics=payload.metrics,
                auto_analyze=True,
            ),
            actor=actor,
        )
        incident.fingerprint = fingerprint
        incident.monitored_target = payload.source
        incident.first_seen_at = payload.timestamp or now
        incident.last_seen_at = payload.timestamp or now
        if payload.observed_value is not None or payload.threshold is not None:
            incident.evidence_json = json.dumps(
                [
                    {
                        "metric_name": metric_name,
                        "observed_value": payload.observed_value,
                        "threshold": payload.threshold,
                        "source": payload.source,
                        "timestamp": (payload.timestamp or now).isoformat(),
                    }
                ]
            )
        db.commit()
        db.refresh(incident)
        self.total_incidents_created += 1
        return {"incident": incident, "deduplicated": False}

    async def _run_loop(self) -> None:
        assert self._stop_event is not None
        while not self._stop_event.is_set():
            db = SessionLocal()
            try:
                snapshot = await self.collect_metrics()
                await self.process_observations(db, snapshot.get("observations", []), dispatch_ai=True)
                self.last_collection_at = snapshot.get("collected_at")
                self.last_collection_error = None
                self.total_collections += 1
            except Exception as exc:
                self.last_collection_error = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "Monitoring collection cycle failed",
                    extra={"extra_data": {"error": self.last_collection_error}},
                )
            finally:
                db.close()

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=max(1.0, settings.MONITORING_INTERVAL_SECONDS),
                )
            except asyncio.TimeoutError:
                continue

    def start(self) -> None:
        """Start the single background monitoring loop if enabled and not already running."""
        if not settings.MONITORING_ENABLED:
            logger.info("Background monitoring disabled via MONITORING_ENABLED=false")
            return
        if self._task and not self._task.done():
            return
        self._ensure_async_primitives()
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop())
        logger.info("Background monitoring loop started")

    async def stop(self) -> None:
        """Gracefully stop the background monitoring loop and any pending AI dispatch tasks."""
        if self._stop_event:
            self._stop_event.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        for task in list(self._bg_tasks):
            task.cancel()
        self._bg_tasks.clear()

    def get_status(self) -> Dict[str, Any]:
        return {
            "monitoring_enabled": settings.MONITORING_ENABLED,
            "running": bool(self._task and not self._task.done()),
            "sampling_interval_seconds": settings.MONITORING_INTERVAL_SECONDS,
            "consecutive_violations_required": settings.MONITORING_CONSECUTIVE_VIOLATIONS,
            "hysteresis_margin": settings.MONITORING_HYSTERESIS_MARGIN,
            "cooldown_seconds": settings.MONITORING_COOLDOWN_SECONDS,
            "last_collection_at": self.last_collection_at,
            "last_collection_error": self.last_collection_error,
            "total_collections": self.total_collections,
            "total_incidents_created": self.total_incidents_created,
            "total_deduplicated": self.total_deduplicated,
            "monitored_targets": settings.MONITORING_TARGETS,
            "thresholds": {
                "cpu_warning": settings.MONITORING_CPU_WARNING,
                "cpu_critical": settings.MONITORING_CPU_CRITICAL,
                "memory_warning": settings.MONITORING_MEMORY_WARNING,
                "memory_critical": settings.MONITORING_MEMORY_CRITICAL,
                "disk_warning": settings.MONITORING_DISK_WARNING,
                "disk_critical": settings.MONITORING_DISK_CRITICAL,
            },
        }


monitoring_service = MonitoringService()
