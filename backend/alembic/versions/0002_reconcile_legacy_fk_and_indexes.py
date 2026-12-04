"""Reconcile legacy audit_logs FK (CASCADE -> SET NULL) and missing indexes.

Revision ID: 0002_reconcile_fk_idx
Revises: 273c28a8491a
Create Date: 2026-12-05 02:39:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_reconcile_fk_idx"
down_revision: Union[str, Sequence[str], None] = "273c28a8491a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Rebuild audit_logs in SQLite so incident_id FK uses ON DELETE SET NULL instead of CASCADE
    with op.batch_alter_table("audit_logs", schema=None, recreate="always") as batch_op:
        batch_op.create_foreign_key(
            "fk_audit_logs_incident_id_incidents",
            "incidents",
            ["incident_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_index(
        "ix_audit_logs_original_incident_id",
        "audit_logs",
        ["original_incident_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_executions_runbook_id",
        "executions",
        ["runbook_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_incidents_fingerprint",
        "incidents",
        ["fingerprint"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_incidents_fingerprint", table_name="incidents", if_exists=True)
    op.drop_index("ix_executions_runbook_id", table_name="executions", if_exists=True)
    op.drop_index("ix_audit_logs_original_incident_id", table_name="audit_logs", if_exists=True)
