"""reports: laudos gerados por profissional, com conteúdo criptografado e RLS

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="generating"),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("generate_job_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_encrypted", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="SET NULL"),
        sa.CheckConstraint(
            "status IN ('generating', 'draft', 'approved', 'failed')", name="ck_reports_status"
        ),
    )
    op.create_index("ix_reports_owner_patient", "reports", ["owner_id", "patient_id"])
    op.create_index("ix_reports_owner_status", "reports", ["owner_id", "status"])
    op.execute("ALTER TABLE reports ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE reports FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY reports_owner_isolation ON reports
            FOR ALL
            USING (owner_id = {OWNER_CONTEXT})
            WITH CHECK (owner_id = {OWNER_CONTEXT})
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS reports_owner_isolation ON reports")
    op.drop_table("reports")
