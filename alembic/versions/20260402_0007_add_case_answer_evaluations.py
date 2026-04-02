"""Add case answer evaluation jobs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260402_0007"
down_revision = "20260402_0006"
branch_labels = None
depends_on = None


case_answer_evaluation_status_enum = sa.Enum(
    "pending",
    "processing",
    "completed",
    "failed",
    name="case_answer_evaluation_status_enum",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "case_answer_evaluations",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("case_answer_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False, server_default=sa.text("'drive-score'")),
        sa.Column("status", case_answer_evaluation_status_enum, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("request_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("response_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("candidate_id", sa.String(length=255), nullable=True),
        sa.Column("candidate_name", sa.String(length=255), nullable=True),
        sa.Column("disciplined_resilience", sa.Float(), nullable=True),
        sa.Column("responsible_innovation", sa.Float(), nullable=True),
        sa.Column("insightful_vision", sa.Float(), nullable=True),
        sa.Column("values_driven_leadership", sa.Float(), nullable=True),
        sa.Column("entrepreneurial_execution", sa.Float(), nullable=True),
        sa.Column("composite", sa.Float(), nullable=True),
        sa.Column("tier", sa.String(length=50), nullable=True),
        sa.Column("authenticity_score", sa.Float(), nullable=True),
        sa.Column("growth_score", sa.Float(), nullable=True),
        sa.Column("is_hidden_talent", sa.Boolean(), nullable=True),
        sa.Column("form_features", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("shap_explanation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_answer_id"], ["case_answers.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("case_answer_id"),
    )
    op.create_index(
        op.f("ix_case_answer_evaluations_application_id"),
        "case_answer_evaluations",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_case_answer_evaluations_composite"),
        "case_answer_evaluations",
        ["composite"],
        unique=False,
    )
    op.create_index(
        op.f("ix_case_answer_evaluations_status"),
        "case_answer_evaluations",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_case_answer_evaluations_tier"),
        "case_answer_evaluations",
        ["tier"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_case_answer_evaluations_tier"), table_name="case_answer_evaluations")
    op.drop_index(op.f("ix_case_answer_evaluations_status"), table_name="case_answer_evaluations")
    op.drop_index(op.f("ix_case_answer_evaluations_composite"), table_name="case_answer_evaluations")
    op.drop_index(op.f("ix_case_answer_evaluations_application_id"), table_name="case_answer_evaluations")
    op.drop_table("case_answer_evaluations")
