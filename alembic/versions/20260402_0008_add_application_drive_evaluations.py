"""Add application drive evaluations."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260402_0008"
down_revision = "20260402_0007"
branch_labels = None
depends_on = None


application_drive_evaluation_status_enum = sa.Enum(
    "pending",
    "processing",
    "completed",
    "failed",
    name="application_drive_evaluation_status_enum",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "application_drive_evaluations",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("audio_extraction_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False, server_default=sa.text("'drive-evaluator'")),
        sa.Column(
            "status",
            application_drive_evaluation_status_enum,
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("request_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("summary_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("results_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("response_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["audio_extraction_id"], ["application_audio_extractions.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("application_id"),
        sa.UniqueConstraint("audio_extraction_id"),
    )
    op.create_index(
        op.f("ix_application_drive_evaluations_status"),
        "application_drive_evaluations",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_application_drive_evaluations_status"), table_name="application_drive_evaluations")
    op.drop_table("application_drive_evaluations")
