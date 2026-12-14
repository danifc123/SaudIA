"""drive: conexão do Google Drive por profissional e índice de metadados dos PDFs, com RLS

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"
TABLES = ("drive_connections", "drive_files")


def upgrade() -> None:
    op.create_table(
        "drive_connections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("oauth_nonce_hash", sa.String(64), nullable=True),
        sa.Column("oauth_nonce_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("folder_id", sa.String(100), nullable=True),
        sa.Column("folder_name", sa.String(300), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(10), nullable=True),
        sa.Column("last_error_code", sa.String(100), nullable=True),
        sa.Column("sync_job_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("owner_id", name="uq_drive_connections_owner"),
        sa.CheckConstraint(
            "status IN ('pending', 'connected', 'needs_reconnect')",
            name="ck_drive_connections_status",
        ),
        sa.CheckConstraint(
            "last_sync_status IS NULL OR last_sync_status IN ('ok', 'failed')",
            name="ck_drive_connections_sync_status",
        ),
    )
    op.create_table(
        "drive_files",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("drive_file_id", sa.String(100), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("modified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("patient_id", sa.Uuid(), nullable=True),
        sa.Column("association_source", sa.String(10), nullable=True),
        sa.Column("unidentified_reason", sa.String(30), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("owner_id", "drive_file_id", name="uq_drive_files_owner_file"),
        sa.CheckConstraint(
            "association_source IS NULL OR association_source IN ('auto', 'manual')",
            name="ck_drive_files_source",
        ),
        sa.CheckConstraint(
            "unidentified_reason IS NULL OR unidentified_reason IN"
            " ('invalid_name', 'patient_not_found', 'ambiguous', 'unlinked')",
            name="ck_drive_files_reason",
        ),
    )
    op.create_index("ix_drive_files_owner_patient", "drive_files", ["owner_id", "patient_id"])
    for table in TABLES:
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


def downgrade() -> None:
    for table in ("drive_files", "drive_connections"):
        op.execute(f"DROP POLICY IF EXISTS {table}_owner_isolation ON {table}")
        op.drop_table(table)
