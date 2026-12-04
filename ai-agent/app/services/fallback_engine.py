"""Deterministic rule-based fallback engine when all LLM providers are unavailable."""

from app.schemas import IncidentAnalysisRequest, IncidentAnalysisResponse


class FallbackEngine:
    """Rule-based incident analyzer using metrics, logs, and symptom indicators."""

    def analyze(self, request: IncidentAnalysisRequest) -> IncidentAnalysisResponse:
        text = f"{request.title} {request.description} {request.logs or ''}".lower()
        metrics = request.metrics or {}
        cpu = float(metrics.get("cpu_usage_percent", metrics.get("cpu", 0)) or 0)
        memory = float(metrics.get("memory_usage_percent", metrics.get("memory", 0)) or 0)
        disk = float(metrics.get("disk_usage_percent", metrics.get("disk", 0)) or 0)

        # 1. High CPU Usage
        if cpu > 85 or any(k in text for k in ("high cpu", "cpu utilization", "cpu spike")):
            evidence = []
            if cpu > 90:
                evidence.append(f"CPU utilization is {cpu}% (>90% threshold)")
            if "cpu" in text:
                evidence.append("High CPU indicators in incident description/logs")
            return IncidentAnalysisResponse(
                category="PERFORMANCE",
                severity="HIGH",
                confidence=0.85,
                root_cause="Possible resource-intensive process consuming excessive CPU.",
                evidence=evidence,
                recommended_action="Investigate top CPU processes and apply controlled recovery.",
                runbook_id="CPU-001",
                risk_level="MEDIUM",
                requires_approval=True,
                explanation="Rule-based fallback detected CPU saturation above normal operating thresholds.",
                provider="rule_based",
                fallback_used=True,
            )

        # 2. Memory Exhaustion
        if memory > 95 or any(k in text for k in ("oom", "memory exhaustion", "out of memory", "memory usage")):
            evidence = []
            if memory > 95:
                evidence.append(f"Memory utilization is {memory}% (>95% threshold)")
            if "memory" in text or "oom" in text:
                evidence.append("Memory pressure indicators in incident description/logs")
            return IncidentAnalysisResponse(
                category="PERFORMANCE",
                severity="CRITICAL" if memory > 95 else "MEDIUM",
                confidence=0.82,
                root_cause="Memory exhaustion due to uncollected cache buffers or memory leak.",
                evidence=evidence,
                recommended_action="Flush non-critical cache buffers and inspect memory allocation.",
                runbook_id="MEMORY-001",
                risk_level="LOW",
                requires_approval=False,
                explanation="Rule-based fallback identified memory pressure.",
                provider="rule_based",
                fallback_used=True,
            )

        # 3. Database Connection Failure
        if any(k in text for k in ("database", "connection refused", "postgres", "mysql", "db health")):
            return IncidentAnalysisResponse(
                category="DATABASE",
                severity="HIGH",
                confidence=0.88,
                root_cause="Probable database service or connectivity issue.",
                evidence=["Database connectivity or health check failure indicators detected"],
                recommended_action="Verify database availability and execute the approved recovery procedure.",
                runbook_id="DB-001",
                risk_level="HIGH",
                requires_approval=True,
                explanation="Rule-based fallback matched database connection failure indicators.",
                provider="rule_based",
                fallback_used=True,
            )

        # 4. Server Down
        if any(k in text for k in ("server down", "server unavailable", "host unreachable", "health check fail", "503", "502")):
            return IncidentAnalysisResponse(
                category="SERVER",
                severity="CRITICAL",
                confidence=0.87,
                root_cause="Probable service or server failure.",
                evidence=["Server availability or health probe failure detected"],
                recommended_action="Diagnose and recover the unavailable server using SERVER-001.",
                runbook_id="SERVER-001",
                risk_level="HIGH",
                requires_approval=True,
                explanation="Rule-based fallback detected server unavailability.",
                provider="rule_based",
                fallback_used=True,
            )

        # 5. Disk Space Exhaustion
        if disk > 90 or any(k in text for k in ("disk full", "no space left", "disk space")):
            return IncidentAnalysisResponse(
                category="STORAGE",
                severity="HIGH",
                confidence=0.80,
                root_cause="Disk space exhaustion on host volume.",
                evidence=["Disk utilization threshold exceeded or storage full error in logs"],
                recommended_action="Archive old logs and reclaim temporary disk space.",
                runbook_id="STORAGE-001",
                risk_level="MEDIUM",
                requires_approval=True,
                explanation="Rule-based fallback detected storage capacity exhaustion.",
                provider="rule_based",
                fallback_used=True,
            )

        # 6. Network Connectivity Failure
        if any(k in text for k in ("dns", "network", "packet loss", "gateway", "port unreachable")):
            return IncidentAnalysisResponse(
                category="NETWORK",
                severity="HIGH",
                confidence=0.78,
                root_cause="Probable DNS resolution or network port reachability failure.",
                evidence=["Network connectivity indicators detected in incident description/logs"],
                recommended_action="Run network connectivity diagnostics (NET-001).",
                runbook_id="NET-001",
                risk_level="LOW",
                requires_approval=False,
                explanation="Rule-based fallback matched network connectivity failure indicators.",
                provider="rule_based",
                fallback_used=True,
            )

        # 6. Unknown / Insufficient Evidence
        return IncidentAnalysisResponse(
            category="UNKNOWN",
            severity="MEDIUM",
            confidence=0.3,
            root_cause="Insufficient evidence to determine root cause automatically.",
            evidence=["No deterministic failure signature matched in logs or metrics"],
            recommended_action="Escalate to an on-call engineer for manual triage.",
            runbook_id=None,
            risk_level="MEDIUM",
            requires_approval=True,
            explanation="Both AI providers were unavailable and rule-based indicators were inconclusive.",
            provider="rule_based",
            fallback_used=True,
        )


fallback_engine = FallbackEngine()
