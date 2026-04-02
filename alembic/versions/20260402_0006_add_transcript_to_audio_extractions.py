"""Add transcript text to application audio extractions."""

from alembic import op
import sqlalchemy as sa


revision = "20260402_0006"
down_revision = "20260402_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "application_audio_extractions",
        sa.Column("transcript_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("application_audio_extractions", "transcript_text")
