"""Add persisted Copilot conversations and messages."""

from alembic import op
import sqlalchemy as sa

revision = "0003_add_copilot_chat"
down_revision = "0002_reconcile_fk_idx"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "chat_conversations" not in existing_tables:
        op.create_table(
            "chat_conversations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("session_id", sa.String(128), nullable=False),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_chat_conversations_id", "chat_conversations", ["id"])
        op.create_index("ix_chat_conversations_session_id", "chat_conversations", ["session_id"])
    if "chat_messages" not in existing_tables:
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("conversation_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("provider", sa.String(32)),
            sa.Column("tools_used", sa.Text()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["conversation_id"], ["chat_conversations.id"], ondelete="CASCADE"
            ),
        )
        op.create_index("ix_chat_messages_id", "chat_messages", ["id"])
        op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("chat_conversations")
