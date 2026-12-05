"""Trusted target registry and isolated disposable demo target fixtures."""

from dataclasses import dataclass, field
from pathlib import Path
import tempfile
from typing import Dict, FrozenSet, Optional, Set


@dataclass(frozen=True)
class TrustedTarget:
    """Authoritative definition of a monitored or remediable target."""

    target_id: str
    target_type: str  # service | cache | storage | worker | database | host
    classification: str  # demo | host | production
    execution_eligible: bool
    enabled: bool
    allowed_operations: FrozenSet[str]
    health_check_type: str
    port: Optional[int] = None
    allowed_ports: FrozenSet[int] = frozenset()


class IsolatedDemoEnvironment:
    """
    Isolated, disposable in-process demo target fixtures for safe Phases 5-8 verification.
    Never touches host processes, host services, or repository files.
    """

    def __init__(self) -> None:
        self._storage_root = Path(tempfile.gettempdir()) / "healtrixops_demo_storage"
        self._storage_root.mkdir(parents=True, exist_ok=True)
        self.reset()

    def reset(self) -> None:
        self.service_healthy: Dict[str, bool] = {
            "demo-web": True,
            "demo-api": True,
        }
        self.cache_memory_percent: Dict[str, float] = {
            "demo-cache": 42.0,
        }
        self.storage_usage_percent: Dict[str, float] = {
            "demo-storage": 45.0,
        }
        self.worker_cpu_percent: Dict[str, float] = {
            "demo-worker": 32.0,
        }
        self.db_ready: Dict[str, bool] = {
            "demo-db": True,
        }
        # Clean demo storage temp dir safely
        for item in self._storage_root.iterdir():
            if item.is_file() and not item.is_symlink():
                item.unlink(missing_ok=True)

    @property
    def storage_root(self) -> Path:
        return self._storage_root

    def inject_service_failure(self, target_id: str) -> None:
        if target_id in self.service_healthy:
            self.service_healthy[target_id] = False

    def restart_service(self, target_id: str) -> bool:
        if target_id not in self.service_healthy:
            return False
        self.service_healthy[target_id] = True
        return True

    def inject_cache_pressure(self, target_id: str, percent: float = 92.0) -> None:
        if target_id in self.cache_memory_percent:
            self.cache_memory_percent[target_id] = percent

    def flush_cache(self, target_id: str, dry_run: bool = False) -> float:
        if target_id not in self.cache_memory_percent:
            raise ValueError(f"Unknown demo cache target '{target_id}'")
        if not dry_run:
            self.cache_memory_percent[target_id] = 48.0
        return self.cache_memory_percent[target_id]

    def inject_storage_pressure(self, target_id: str, percent: float = 94.0) -> Path:
        if target_id not in self.storage_usage_percent:
            raise ValueError(f"Unknown demo storage target '{target_id}'")
        self.storage_usage_percent[target_id] = percent
        temp_file = self._storage_root / "expired_demo.tmp"
        temp_file.write_text("disposable demo temp data\n", encoding="utf-8")
        return temp_file

    def cleanup_storage(self, target_id: str) -> int:
        if target_id not in self.storage_usage_percent:
            raise ValueError(f"Unknown demo storage target '{target_id}'")
        removed = 0
        resolved_root = self._storage_root.resolve()
        for item in self._storage_root.iterdir():
            if item.is_symlink():
                continue
            resolved_item = item.resolve()
            if resolved_item.parent != resolved_root:
                continue
            if item.is_file():
                item.unlink(missing_ok=True)
                removed += 1
        self.storage_usage_percent[target_id] = 40.0
        return removed

    def inject_worker_cpu(self, target_id: str, percent: float = 95.0) -> None:
        if target_id in self.worker_cpu_percent:
            self.worker_cpu_percent[target_id] = percent

    def mitigate_worker_cpu(self, target_id: str) -> float:
        if target_id not in self.worker_cpu_percent:
            raise ValueError(f"Unknown demo worker target '{target_id}'")
        self.worker_cpu_percent[target_id] = 28.0
        return self.worker_cpu_percent[target_id]

    def inject_db_failure(self, target_id: str) -> None:
        if target_id in self.db_ready:
            self.db_ready[target_id] = False

    def restart_db(self, target_id: str) -> bool:
        if target_id not in self.db_ready:
            return False
        self.db_ready[target_id] = True
        return True


class TrustedTargetRegistry:
    """Authoritative registry mapping canonical target IDs to allowed operations."""

    def __init__(self) -> None:
        self._targets: Dict[str, TrustedTarget] = {
            "demo-web": TrustedTarget(
                target_id="demo-web",
                target_type="service",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset(
                    {"docker_restart_server", "docker_restart_app_service", "diagnose_network_connectivity"}
                ),
                health_check_type="http_health_probe",
                port=8081,
                allowed_ports=frozenset({8081}),
            ),
            "demo-api": TrustedTarget(
                target_id="demo-api",
                target_type="service",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset(
                    {"docker_restart_server", "docker_restart_app_service", "diagnose_network_connectivity"}
                ),
                health_check_type="http_health_probe",
                port=8082,
                allowed_ports=frozenset({8082}),
            ),
            "demo-cache": TrustedTarget(
                target_id="demo-cache",
                target_type="cache",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset({"flush_memory_cache"}),
                health_check_type="metric_threshold_check",
            ),
            "demo-storage": TrustedTarget(
                target_id="demo-storage",
                target_type="storage",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset({"cleanup_disk_storage"}),
                health_check_type="demo_storage_check",
            ),
            "demo-worker": TrustedTarget(
                target_id="demo-worker",
                target_type="worker",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset({"mitigate_high_cpu_process"}),
                health_check_type="metric_threshold_check",
            ),
            "demo-db": TrustedTarget(
                target_id="demo-db",
                target_type="database",
                classification="demo",
                execution_eligible=True,
                enabled=True,
                allowed_operations=frozenset({"docker_restart_database", "diagnose_network_connectivity"}),
                health_check_type="db_readiness_probe",
                port=5432,
                allowed_ports=frozenset({5432}),
            ),
            "host": TrustedTarget(
                target_id="host",
                target_type="host",
                classification="host",
                execution_eligible=False,
                enabled=True,
                allowed_operations=frozenset(),
                health_check_type="metric_threshold_check",
            ),
        }

    def get_target(self, target_id: Optional[str]) -> Optional[TrustedTarget]:
        if not target_id:
            return None
        return self._targets.get(target_id.strip().lower())

    def is_eligible_for_action(self, target_id: Optional[str], action_identifier: str) -> bool:
        target = self.get_target(target_id)
        if not target or not target.enabled or not target.execution_eligible:
            return False
        if target.classification != "demo":
            return False
        return action_identifier in target.allowed_operations


target_registry = TrustedTargetRegistry()
demo_env = IsolatedDemoEnvironment()
