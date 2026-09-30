"""Least-privilege database role `ocular_gateway` + tenant RLS policies.

Defense in depth (docs/DATABASE_SECURITY.md). This revision:

  1. creates the group role `ocular_gateway` as NOLOGIN (no password, cannot
     connect). Operators grant it to a login role managed outside git:
         CREATE ROLE ocular_gateway_app LOGIN PASSWORD '<from Secrets Manager>';
         GRANT ocular_gateway TO ocular_gateway_app;
  2. grants only the tables/columns/operations the Gateway uses — no DELETE,
     no TRUNCATE, column-level UPDATE;
  3. adds PERMISSIVE policies `TO ocular_gateway` only. Policies of other roles
     (Supabase `authenticated`, `anon`, `service_role`) are untouched;
  4. enables RLS on the tables (already enabled on Supabase — idempotent).

Tenant context comes from transaction-local settings written by the Gateway
(app/core/db_context.py). Without context every policy matches nothing.

No BYPASSRLS anywhere.

Revision ID: 0004_gateway_role_and_rls
Revises: 0003_credential_expiry_and_admin
Create Date: 2026-09-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0004_gateway_role_and_rls"
down_revision: str | None = "0003_credential_expiry_and_admin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "ocular_gateway"
ORG = "gateway_ctx_organization_id()"
TOKEN = "gateway_ctx_token_hash()"
USER = "gateway_ctx_user_id()"

TABLES = (
    "connectors",
    "connector_credentials",
    "ingestion_sessions",
    "processing_jobs",
    "event_log",
    "audit_logs",
    "org_members",
)

GRANTS = [
    "GRANT SELECT, INSERT ON connectors TO ocular_gateway",
    "GRANT UPDATE (last_seen_at, updated_at, status, version, queue_depth, disk_usage,"
    " devices_detected) ON connectors TO ocular_gateway",
    "GRANT SELECT, INSERT ON connector_credentials TO ocular_gateway",
    "GRANT UPDATE (last_used_at, status, revoked_at) ON connector_credentials TO ocular_gateway",
    "GRANT SELECT, INSERT ON ingestion_sessions TO ocular_gateway",
    "GRANT UPDATE (status, last_activity_at, updated_at) ON ingestion_sessions TO ocular_gateway",
    "GRANT SELECT, INSERT ON processing_jobs TO ocular_gateway",
    "GRANT INSERT ON event_log TO ocular_gateway",
    "GRANT INSERT ON audit_logs TO ocular_gateway",
    "GRANT SELECT (organization_id, user_id, role, created_at) ON org_members TO ocular_gateway",
]

# (table, policy name suffix, command, USING, WITH CHECK)
POLICIES = [
    ("connectors", "select", "SELECT", f"organization_id = {ORG}", None),
    ("connectors", "insert", "INSERT", None, f"organization_id = {ORG}"),
    ("connectors", "update", "UPDATE", f"organization_id = {ORG}", f"organization_id = {ORG}"),
    # Auth reads the credential by its hash before the tenant is known.
    (
        "connector_credentials",
        "select",
        "SELECT",
        f"token_hash = {TOKEN} OR organization_id = {ORG}",
        None,
    ),
    ("connector_credentials", "insert", "INSERT", None, f"organization_id = {ORG}"),
    (
        "connector_credentials",
        "update",
        "UPDATE",
        f"token_hash = {TOKEN} OR organization_id = {ORG}",
        f"token_hash = {TOKEN} OR organization_id = {ORG}",
    ),
    ("ingestion_sessions", "select", "SELECT", f"organization_id = {ORG}", None),
    ("ingestion_sessions", "insert", "INSERT", None, f"organization_id = {ORG}"),
    (
        "ingestion_sessions",
        "update",
        "UPDATE",
        f"organization_id = {ORG}",
        f"organization_id = {ORG}",
    ),
    ("processing_jobs", "select", "SELECT", f"organization_id = {ORG}", None),
    ("processing_jobs", "insert", "INSERT", None, f"organization_id = {ORG}"),
    ("event_log", "insert", "INSERT", None, f"organization_id = {ORG}"),
    ("audit_logs", "insert", "INSERT", None, f"organization_id = {ORG}"),
    ("org_members", "select", "SELECT", f"user_id = {USER}", None),
]

CONTEXT_FUNCTIONS = {
    "gateway_ctx_organization_id": ("uuid", "app.organization_id"),
    "gateway_ctx_user_id": ("uuid", "app.user_id"),
    "gateway_ctx_token_hash": ("text", "app.token_hash"),
}


def _policy_name(table: str, suffix: str) -> str:
    return f"ocular_gateway_{table}_{suffix}"


def upgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROLE}') THEN
                CREATE ROLE {ROLE} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
            END IF;
        END
        $$
        """
    )
    for name, (sql_type, setting) in CONTEXT_FUNCTIONS.items():
        # NULLIF: after a transaction ends, a local setting reads back as '' —
        # it must mean "no context", never an error or a match.
        op.execute(
            f"""
            CREATE OR REPLACE FUNCTION {name}() RETURNS {sql_type}
            LANGUAGE sql STABLE
            AS $$ SELECT NULLIF(current_setting('{setting}', true), '')::{sql_type} $$
            """
        )
        op.execute(f"REVOKE ALL ON FUNCTION {name}() FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {name}() TO {ROLE}")

    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE}")
    for statement in GRANTS:
        op.execute(statement)

    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    for table, suffix, command, using, check in POLICIES:
        name = _policy_name(table, suffix)
        op.execute(f"DROP POLICY IF EXISTS {name} ON {table}")
        clauses = ""
        if using:
            clauses += f" USING ({using})"
        if check:
            clauses += f" WITH CHECK ({check})"
        op.execute(f"CREATE POLICY {name} ON {table} AS PERMISSIVE FOR {command} TO {ROLE}{clauses}")


def downgrade() -> None:
    for table, suffix, _command, _using, _check in POLICIES:
        op.execute(f"DROP POLICY IF EXISTS {_policy_name(table, suffix)} ON {table}")
    for table in TABLES:
        op.execute(f"REVOKE ALL ON {table} FROM {ROLE}")
    for name in CONTEXT_FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {name}()")
    # RLS stays enabled and the role is kept: other objects/logins may depend on them.
