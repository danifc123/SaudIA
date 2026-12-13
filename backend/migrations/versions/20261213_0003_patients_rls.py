"""patients: papel da aplicação, tabela de pacientes e RLS por dono

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

APP_ROLE = "saudia_app"
DATA_PRIVILEGES = "SELECT, INSERT, UPDATE, DELETE"
OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"


def upgrade() -> None:
    # Papel da aplicação: sem login, sem superusuário e sem bypass de RLS (superusuário ignora RLS)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
                CREATE ROLE {APP_ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS;
            END IF;
        END $$
        """
    )
    op.execute(f"GRANT {APP_ROLE} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute(f"GRANT {DATA_PRIVILEGES} ON ALL TABLES IN SCHEMA public TO {APP_ROLE}")
    op.execute(f"REVOKE ALL ON alembic_version FROM {APP_ROLE}")
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT {DATA_PRIVILEGES} ON TABLES TO {APP_ROLE}"
    )

    op.create_table(
        "patients",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("identification_number", sa.String(20), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "uq_patients_owner_name_identification",
        "patients",
        ["owner_id", sa.text("lower(name)"), sa.text("coalesce(identification_number, '')")],
        unique=True,
    )

    op.execute("ALTER TABLE patients ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE patients FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY patients_owner_isolation ON patients
            FOR ALL
            USING (owner_id = {OWNER_CONTEXT})
            WITH CHECK (owner_id = {OWNER_CONTEXT})
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS patients_owner_isolation ON patients")
    op.drop_table("patients")
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE {DATA_PRIVILEGES} ON TABLES FROM {APP_ROLE}"
    )
    op.execute(f"DROP OWNED BY {APP_ROLE}")
    op.execute(f"DROP ROLE IF EXISTS {APP_ROLE}")
