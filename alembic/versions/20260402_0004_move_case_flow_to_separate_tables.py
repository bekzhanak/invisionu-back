"""Move case flow to separate tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260402_0004"
down_revision = "20260402_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_questions",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    op.create_table(
        "case_answers",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("case_question_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("answer_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_question_id"], ["case_questions.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("application_id", "case_question_id"),
    )
    op.create_index(op.f("ix_case_answers_application_id"), "case_answers", ["application_id"], unique=False)
    op.create_index(op.f("ix_case_answers_case_question_id"), "case_answers", ["case_question_id"], unique=False)

    op.drop_column("applications", "case_answer_data")
    op.drop_column("applications", "case_question")


def downgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("case_question", sa.Text(), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("case_answer_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    op.drop_index(op.f("ix_case_answers_case_question_id"), table_name="case_answers")
    op.drop_index(op.f("ix_case_answers_application_id"), table_name="case_answers")
    op.drop_table("case_answers")
    op.drop_table("case_questions")
