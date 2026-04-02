"""Add application audio extraction jobs."""

from alembic import op
import sqlalchemy as sa


revision = "20260402_0005"
down_revision = "20260402_0004"
branch_labels = None
depends_on = None


audio_extraction_status_enum = sa.Enum(
    "pending",
    "processing",
    "completed",
    "failed",
    name="audio_extraction_status_enum",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "application_audio_extractions",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("application_file_id", sa.Integer(), nullable=False),
        sa.Column("source_object_key", sa.String(length=500), nullable=False),
        sa.Column("audio_object_key", sa.String(length=500), nullable=True),
        sa.Column("audio_mime_type", sa.String(length=255), nullable=True),
        sa.Column("audio_size_bytes", sa.Integer(), nullable=True),
        sa.Column("status", audio_extraction_status_enum, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["application_file_id"], ["application_files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("application_id"),
    )
    op.create_index(
        op.f("ix_application_audio_extractions_application_file_id"),
        "application_audio_extractions",
        ["application_file_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_application_audio_extractions_status"),
        "application_audio_extractions",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_application_audio_extractions_status"), table_name="application_audio_extractions")
    op.drop_index(
        op.f("ix_application_audio_extractions_application_file_id"),
        table_name="application_audio_extractions",
    )
    op.drop_table("application_audio_extractions")
