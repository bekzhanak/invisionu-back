"""Create applicants table."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260401_0001"
down_revision = None
branch_labels = None
depends_on = None


gender_enum = sa.Enum("Male", "Female", name="gender_enum", native_enum=False)
identity_document_type_enum = sa.Enum(
    "Passport",
    "ID",
    name="identity_document_type_enum",
    native_enum=False,
)
english_exam_type_enum = sa.Enum(
    "IELTS 6.0",
    "TOEFL iBT 60-78",
    name="english_exam_type_enum",
    native_enum=False,
)
certificate_type_enum = sa.Enum(
    "UNT",
    "NIS 12 Grade Certificate",
    name="certificate_type_enum",
    native_enum=False,
)
application_status_enum = sa.Enum(
    "new",
    "in_review",
    "shortlisted",
    "rejected",
    "accepted",
    name="application_status_enum",
    native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "applicants",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("patronymic", sa.String(length=100), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("gender", gender_enum, nullable=False),
        sa.Column("citizenship", sa.String(length=100), nullable=False),
        sa.Column("iin", sa.String(length=20), nullable=False),
        sa.Column("identity_document_type", identity_document_type_enum, nullable=False),
        sa.Column("document_no", sa.String(length=50), nullable=False),
        sa.Column("authority", sa.String(length=255), nullable=False),
        sa.Column("date_of_issue", sa.Date(), nullable=False),
        sa.Column("id_document_file_url", sa.String(length=500), nullable=False),
        sa.Column("address_country", sa.String(length=100), nullable=False),
        sa.Column("address_region", sa.String(length=100), nullable=False),
        sa.Column("address_city", sa.String(length=100), nullable=False),
        sa.Column("address_street", sa.String(length=150), nullable=False),
        sa.Column("address_house", sa.String(length=20), nullable=False),
        sa.Column("address_apartment", sa.String(length=20), nullable=True),
        sa.Column("mobile_phone", sa.String(length=30), nullable=False),
        sa.Column("instagram_handle", sa.String(length=100), nullable=True),
        sa.Column("telegram_handle", sa.String(length=100), nullable=True),
        sa.Column("whatsapp_number", sa.String(length=30), nullable=True),
        sa.Column("presentation_link", sa.String(length=500), nullable=False),
        sa.Column("english_exam_type", english_exam_type_enum, nullable=False),
        sa.Column("english_results_file_url", sa.String(length=500), nullable=False),
        sa.Column("certificate_type", certificate_type_enum, nullable=False),
        sa.Column("certificate_file_url", sa.String(length=500), nullable=False),
        sa.Column("parent_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("additional_documents_urls", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("personality_test_answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "application_status",
            application_status_enum,
            nullable=False,
            server_default=sa.text("'new'"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("document_no"),
        sa.UniqueConstraint("iin"),
    )
    op.create_index(op.f("ix_applicants_address_city"), "applicants", ["address_city"], unique=False)
    op.create_index(op.f("ix_applicants_application_status"), "applicants", ["application_status"], unique=False)
    op.create_index(op.f("ix_applicants_gender"), "applicants", ["gender"], unique=False)
    op.create_index(op.f("ix_applicants_last_name"), "applicants", ["last_name"], unique=False)
    op.create_index(op.f("ix_applicants_mobile_phone"), "applicants", ["mobile_phone"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_applicants_mobile_phone"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_last_name"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_gender"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_application_status"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_address_city"), table_name="applicants")
    op.drop_table("applicants")
