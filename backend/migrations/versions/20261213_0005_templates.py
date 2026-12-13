"""templates: modelos de laudo com estrutura JSON, PDF original cifrado e RLS por dono

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "templates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="importing"),
        sa.Column("content", postgresql.JSONB(), nullable=True),
        sa.Column("original_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("declared_no_patient_data_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("import_job_id", sa.Uuid(), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "status IN ('importing', 'review', 'confirmed', 'failed')", name="ck_templates_status"
        ),
    )
    op.create_index(
        "uq_templates_owner_name", "templates", ["owner_id", sa.text("lower(name)")], unique=True
    )
    op.execute("ALTER TABLE templates ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE templates FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY templates_owner_isolation ON templates
            FOR ALL
            USING (owner_id = {OWNER_CONTEXT})
            WITH CHECK (owner_id = {OWNER_CONTEXT})
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS templates_owner_isolation ON templates")
    op.drop_table("templates")
