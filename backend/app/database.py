"""SQLite database engine, session management, and initialization."""

from pathlib import Path
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

# Ensure data directory exists for SQLite file
if settings.DATABASE_URL.startswith("sqlite:///"):
    db_path_str = settings.DATABASE_URL.replace("sqlite:///", "", 1)
    if db_path_str and db_path_str != ":memory:":
        db_path = Path(db_path_str)
        if not db_path.is_absolute():
            db_path = Path(__file__).resolve().parent.parent / db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign key constraints on SQLite connections."""
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all database tables and apply safe non-destructive schema upgrades."""
    # Import models so they are registered with Base.metadata
    from app.models import incident, ticket, execution, audit, verification, chat  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Non-destructive upgrade for existing SQLite databases
    if settings.DATABASE_URL.startswith("sqlite"):
        with engine.begin() as conn:
            audit_cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(audit_logs)")).fetchall()
            }
            if "original_incident_id" not in audit_cols:
                conn.execute(text("ALTER TABLE audit_logs ADD COLUMN original_incident_id INTEGER"))
                conn.execute(
                    text(
                        "UPDATE audit_logs SET original_incident_id = incident_id "
                        "WHERE original_incident_id IS NULL AND incident_id IS NOT NULL"
                    )
                )

            incident_cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(incidents)")).fetchall()
            }
            incident_upgrades = {
                "fingerprint": "ALTER TABLE incidents ADD COLUMN fingerprint VARCHAR(255)",
                "monitored_target": "ALTER TABLE incidents ADD COLUMN monitored_target VARCHAR(150)",
                "occurrence_count": "ALTER TABLE incidents ADD COLUMN occurrence_count INTEGER NOT NULL DEFAULT 1",
                "first_seen_at": "ALTER TABLE incidents ADD COLUMN first_seen_at DATETIME",
                "last_seen_at": "ALTER TABLE incidents ADD COLUMN last_seen_at DATETIME",
                "evidence_json": "ALTER TABLE incidents ADD COLUMN evidence_json TEXT",
                "analysis_status": "ALTER TABLE incidents ADD COLUMN analysis_status VARCHAR(30) NOT NULL DEFAULT 'PENDING'",
                "analysis_confidence": "ALTER TABLE incidents ADD COLUMN analysis_confidence VARCHAR(20)",
                "recommended_runbook_id": "ALTER TABLE incidents ADD COLUMN recommended_runbook_id VARCHAR(50)",
                "recommended_runbook_version": "ALTER TABLE incidents ADD COLUMN recommended_runbook_version VARCHAR(30)",
                "analysis_provider": "ALTER TABLE incidents ADD COLUMN analysis_provider VARCHAR(50)",
                "analysis_model": "ALTER TABLE incidents ADD COLUMN analysis_model VARCHAR(100)",
                "analysis_fallback_used": "ALTER TABLE incidents ADD COLUMN analysis_fallback_used INTEGER",
                "analysis_json": "ALTER TABLE incidents ADD COLUMN analysis_json TEXT",
                "analyzed_at": "ALTER TABLE incidents ADD COLUMN analyzed_at DATETIME",
                "original_severity": "ALTER TABLE incidents ADD COLUMN original_severity VARCHAR(20)",
                "ai_severity": "ALTER TABLE incidents ADD COLUMN ai_severity VARCHAR(20)",
                "effective_severity": "ALTER TABLE incidents ADD COLUMN effective_severity VARCHAR(20)",
                "is_seeded": "ALTER TABLE incidents ADD COLUMN is_seeded INTEGER NOT NULL DEFAULT 0",
            }
            for col_name, ddl in incident_upgrades.items():
                if col_name not in incident_cols:
                    conn.execute(text(ddl))

            def _add_missing_cols(table: str, upgrades: dict[str, str]) -> None:
                existing = {
                    row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
                }
                for col, stmt in upgrades.items():
                    if col not in existing:
                        conn.execute(text(stmt))

            _add_missing_cols(
                "executions",
                {
                    "runbook_id": "ALTER TABLE executions ADD COLUMN runbook_id VARCHAR(50)",
                    "runbook_version": "ALTER TABLE executions ADD COLUMN runbook_version VARCHAR(30)",
                    "target_id": "ALTER TABLE executions ADD COLUMN target_id VARCHAR(150)",
                    "parameters_json": "ALTER TABLE executions ADD COLUMN parameters_json TEXT",
                    "requested_by": "ALTER TABLE executions ADD COLUMN requested_by VARCHAR(100)",
                    "approved_by": "ALTER TABLE executions ADD COLUMN approved_by VARCHAR(100)",
                    "execution_mode": "ALTER TABLE executions ADD COLUMN execution_mode VARCHAR(30) NOT NULL DEFAULT 'mock'",
                    "verification_status": "ALTER TABLE executions ADD COLUMN verification_status VARCHAR(30) NOT NULL DEFAULT 'PENDING'",
                    "error_reason": "ALTER TABLE executions ADD COLUMN error_reason TEXT",
                    "duration_ms": "ALTER TABLE executions ADD COLUMN duration_ms INTEGER",
                    "is_seeded": "ALTER TABLE executions ADD COLUMN is_seeded INTEGER NOT NULL DEFAULT 0",
                },
            )
            _add_missing_cols(
                "approvals",
                {
                    "runbook_id": "ALTER TABLE approvals ADD COLUMN runbook_id VARCHAR(50)",
                    "runbook_version": "ALTER TABLE approvals ADD COLUMN runbook_version VARCHAR(30)",
                    "target_id": "ALTER TABLE approvals ADD COLUMN target_id VARCHAR(150)",
                    "parameters_json": "ALTER TABLE approvals ADD COLUMN parameters_json TEXT",
                    "requested_by": "ALTER TABLE approvals ADD COLUMN requested_by VARCHAR(100)",
                    "approval_snapshot_hash": "ALTER TABLE approvals ADD COLUMN approval_snapshot_hash VARCHAR(128)",
                    "decision_comment": "ALTER TABLE approvals ADD COLUMN decision_comment TEXT",
                    "is_seeded": "ALTER TABLE approvals ADD COLUMN is_seeded INTEGER NOT NULL DEFAULT 0",
                    "expires_at": "ALTER TABLE approvals ADD COLUMN expires_at DATETIME",
                },
            )
            _add_missing_cols(
                "tickets",
                {
                    "history_json": "ALTER TABLE tickets ADD COLUMN history_json TEXT",
                    "resolution_summary": "ALTER TABLE tickets ADD COLUMN resolution_summary TEXT",
                    "escalation_reason": "ALTER TABLE tickets ADD COLUMN escalation_reason TEXT",
                },
            )
