"""Replace applicants with application tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260402_0003"
down_revision = "20260402_0002"
branch_labels = None
depends_on = None


gender_enum = sa.Enum("Male", "Female", name="gender_enum", native_enum=False)
application_section_enum = sa.Enum(
    "profile",
    "identity",
    "family",
    "address",
    "contacts",
    "education",
    "questionnaire",
    "social_support",
    "consents",
    "case_response",
    name="application_section_enum",
    native_enum=False,
)
application_file_category_enum = sa.Enum(
    "id_document",
    "english_results",
    "certificate",
    "additional_document",
    "social_status_document",
    "father_income_document",
    "mother_income_document",
    "guardian_income_document",
    name="application_file_category_enum",
    native_enum=False,
)
form_status_enum = sa.Enum("draft", "submitted", name="form_status_enum", native_enum=False)
pipeline_stage_enum = sa.Enum(
    "pending",
    "case_sent",
    "case_answered",
    "committee_review",
    "decision_sent",
    name="pipeline_stage_enum",
    native_enum=False,
)
decision_status_enum = sa.Enum(
    "pending",
    "shortlisted",
    "discussion",
    "rejected",
    name="decision_status_enum",
    native_enum=False,
)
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
    op.drop_index(op.f("ix_applicants_mobile_phone"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_last_name"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_gender"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_application_status"), table_name="applicants")
    op.drop_index(op.f("ix_applicants_address_city"), table_name="applicants")
    op.drop_table("applicants")

    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=True),
        sa.Column("last_name", sa.String(length=100), nullable=True),
        sa.Column("iin", sa.String(length=20), nullable=True),
        sa.Column("mobile_phone", sa.String(length=30), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("gender", gender_enum, nullable=True),
        sa.Column("current_section", application_section_enum, nullable=True),
        sa.Column("profile_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("identity_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("family_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("address_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("contacts_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("education_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("questionnaire_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("social_support_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("consents_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("case_question", sa.Text(), nullable=True),
        sa.Column("case_answer_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("form_status", form_status_enum, nullable=False, server_default=sa.text("'draft'")),
        sa.Column("pipeline_stage", pipeline_stage_enum, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("decision_status", decision_status_enum, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("case_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("case_answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id"),
        sa.UniqueConstraint("iin"),
    )
    op.create_index(op.f("ix_applications_city"), "applications", ["city"], unique=False)
    op.create_index(op.f("ix_applications_decision_status"), "applications", ["decision_status"], unique=False)
    op.create_index(op.f("ix_applications_form_status"), "applications", ["form_status"], unique=False)
    op.create_index(op.f("ix_applications_gender"), "applications", ["gender"], unique=False)
    op.create_index(op.f("ix_applications_last_name"), "applications", ["last_name"], unique=False)
    op.create_index(op.f("ix_applications_mobile_phone"), "applications", ["mobile_phone"], unique=False)
    op.create_index(op.f("ix_applications_pipeline_stage"), "applications", ["pipeline_stage"], unique=False)

    op.create_table(
        "application_files",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("section", application_section_enum, nullable=False),
        sa.Column("category", application_file_category_enum, nullable=False),
        sa.Column("object_key", sa.String(length=500), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
    )
    op.create_index(op.f("ix_application_files_application_id"), "application_files", ["application_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_application_files_application_id"), table_name="application_files")
    op.drop_table("application_files")
    op.drop_index(op.f("ix_applications_pipeline_stage"), table_name="applications")
    op.drop_index(op.f("ix_applications_mobile_phone"), table_name="applications")
    op.drop_index(op.f("ix_applications_last_name"), table_name="applications")
    op.drop_index(op.f("ix_applications_gender"), table_name="applications")
    op.drop_index(op.f("ix_applications_form_status"), table_name="applications")
    op.drop_index(op.f("ix_applications_decision_status"), table_name="applications")
    op.drop_index(op.f("ix_applications_city"), table_name="applications")
    op.drop_table("applications")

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
