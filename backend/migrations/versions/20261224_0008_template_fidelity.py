"""template-fidelity: imagens do modelo e do laudo, cifradas e com RLS

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"
ROLE_CHECK = "role IN ('logo', 'image')"
MIME_CHECK = "mime IN ('image/png', 'image/jpeg')"


def _enable_owner_isolation(table: str) -> None:
    """Liga a RLS (inclusive para o dono da tabela) e cria a política por dono."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {table}_owner_isolation ON {table}
            FOR ALL
            USING (owner_id = {OWNER_CONTEXT})
            WITH CHECK (owner_id = {OWNER_CONTEXT})
        """
    )


def upgrade() -> None:
    op.create_table(
        "template_assets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("mime", sa.String(20), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(10), nullable=False),
        sa.Column("content_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_id"], ["templates.id"], ondelete="CASCADE"),
        sa.CheckConstraint(ROLE_CHECK, name="ck_template_assets_role"),
        sa.CheckConstraint(MIME_CHECK, name="ck_template_assets_mime"),
        sa.CheckConstraint("source IN ('uploaded', 'extracted')", name="ck_template_assets_source"),
    )
    op.create_index("ix_template_assets_template", "template_assets", ["template_id"])
    _enable_owner_isolation("template_assets")

    op.create_table(
        "report_assets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("mime", sa.String(20), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("content_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("report_id", "asset_id", name="uq_report_assets_report_asset"),
        sa.CheckConstraint(ROLE_CHECK, name="ck_report_assets_role"),
        sa.CheckConstraint(MIME_CHECK, name="ck_report_assets_mime"),
    )
    _enable_owner_isolation("report_assets")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS report_assets_owner_isolation ON report_assets")
    op.drop_table("report_assets")
    op.execute("DROP POLICY IF EXISTS template_assets_owner_isolation ON template_assets")
    op.drop_table("template_assets")
