"""ai-foundation: credencial de IA por profissional, fila de tarefas e reserva de tarefas

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

APP_ROLE = "saudia_app"
OWNER_CONTEXT = "nullif(current_setting('app.current_user_id', true), '')::uuid"


def _enable_owner_rls(table: str, policy: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {policy} ON {table}
            FOR ALL
            USING (owner_id = {OWNER_CONTEXT})
            WITH CHECK (owner_id = {OWNER_CONTEXT})
        """
    )


def upgrade() -> None:
    # region Credencial de IA
    op.create_table(
        "ai_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("base_url", sa.String(300), nullable=True),
        sa.Column("encrypted_api_key", sa.Text(), nullable=False),
        sa.Column("key_suffix", sa.String(8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("owner_id", name="uq_ai_credentials_owner"),
    )
    _enable_owner_rls("ai_credentials", "ai_credentials_owner_isolation")
    # endregion

    # region Fila de tarefas
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(100), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed')", name="ck_jobs_status"
        ),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])
    _enable_owner_rls("jobs", "jobs_owner_isolation")

    # Reserva sem duplicidade. SECURITY DEFINER: o worker acha tarefas de qualquer dono, mas só
    # recebe identificadores (nunca payload); a execução ocorre depois, sob a RLS do dono.
    # O dono da função precisa ignorar RLS (superusuário ou BYPASSRLS), como o papel de migração.
    op.execute(
        f"""
        CREATE FUNCTION claim_next_job(p_now timestamptz, p_lock_seconds integer)
        RETURNS TABLE (job_id uuid, job_owner_id uuid, job_type text)
        LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
            UPDATE jobs
               SET status = 'running',
                   attempts = attempts + 1,
                   locked_until = p_now + make_interval(secs => p_lock_seconds),
                   updated_at = p_now
             WHERE jobs.id = (
                SELECT j.id FROM jobs j
                 WHERE (j.status = 'pending' AND j.run_after <= p_now)
                    OR (j.status = 'running' AND j.locked_until < p_now)
                 ORDER BY j.run_after, j.created_at
                 FOR UPDATE SKIP LOCKED
                 LIMIT 1)
            RETURNING jobs.id, jobs.owner_id, jobs.type
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION claim_next_job(timestamptz, integer) FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION claim_next_job(timestamptz, integer) TO {APP_ROLE}")
    # endregion


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS claim_next_job(timestamptz, integer)")
    op.execute("DROP POLICY IF EXISTS jobs_owner_isolation ON jobs")
    op.drop_table("jobs")
    op.execute("DROP POLICY IF EXISTS ai_credentials_owner_isolation ON ai_credentials")
    op.drop_table("ai_credentials")
