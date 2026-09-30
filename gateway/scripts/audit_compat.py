"""Read-only compatibility checks for migrations 0001-0004 + aggregated data profile.

Used by scripts/audit_schema.py. Every query is a catalog read or an aggregate
(`count(*) … GROUP BY`) — no row identifiers, tokens, hashes or PHI are read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.ingestion.state_machine import IngestionStatus

if TYPE_CHECKING:
    from scripts.audit_schema import Report

PIPELINE_TABLES = (
    "connectors",
    "connector_credentials",
    "ingestion_sessions",
    "processing_jobs",
    "event_log",
    "audit_logs",
    "org_members",
)
GATEWAY_FUNCTIONS = (
    "gateway_ctx_organization_id",
    "gateway_ctx_user_id",
    "gateway_ctx_token_hash",
)
# Values the Gateway defaults / Admin API rely on.
DEFAULT_ADMIN_ROLES = {"owner", "admin"}


async def _rows(conn: AsyncConnection, sql: str, **params: Any) -> list[dict[str, Any]]:
    result = await conn.execute(text(sql), params)
    return [dict(r._mapping) for r in result]


async def _scalar(conn: AsyncConnection, sql: str, **params: Any) -> Any:
    return (await conn.execute(text(sql), params)).scalar()


async def _table_exists(conn: AsyncConnection, table: str) -> bool:
    return bool(
        await _scalar(
            conn,
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_name = :t)",
            t=table,
        )
    )


async def _column_exists(conn: AsyncConnection, table: str, column: str) -> bool:
    return bool(
        await _scalar(
            conn,
            "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = :t AND column_name = :c)",
            t=table,
            c=column,
        )
    )


async def check_migration_compatibility(conn: AsyncConnection, report: Report) -> None:
    compat: dict[str, Any] = {}
    report.compat = compat

    # ---------------------------------------------------------------- server / role
    compat["server_version"] = await _scalar(conn, "SHOW server_version")
    role = (
        await _rows(
            conn,
            """
            SELECT r.rolname, r.rolsuper, r.rolcreaterole, r.rolbypassrls,
                   has_database_privilege(current_database(), 'CREATE') AS can_create_in_db
            FROM pg_roles r WHERE r.rolname = current_user
            """,
        )
    )[0]
    compat["connected_role"] = role
    compat["alembic_version_table"] = await _table_exists(conn, "gateway_alembic_version")

    owners = await _rows(
        conn,
        """
        SELECT c.relname AS table, pg_get_userbyid(c.relowner) AS owner,
               pg_has_role(current_user, c.relowner, 'USAGE') AS is_owner_member
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND c.relkind = 'r' AND c.relname = ANY(:t)
        ORDER BY c.relname
        """,
        t=list(PIPELINE_TABLES),
    )
    compat["table_owners"] = owners

    # ---------------------------------------------------------------- 0001 / 0002
    if compat["alembic_version_table"]:
        compat["alembic_version"] = await _scalar(
            conn, "SELECT string_agg(version_num, ',') FROM gateway_alembic_version"
        )
        report.add(
            "WARN", "(0001)", f"gateway_alembic_version already exists: {compat['alembic_version']}"
        )
    else:
        report.add(
            "INFO", "(0001)", "gateway_alembic_version absent — `alembic stamp` not done yet"
        )
    for table, column in (
        ("ingestion_sessions", "request_fingerprint"),
        ("processing_jobs", "correlation_id"),
        ("connector_credentials", "expires_at"),
    ):
        present = await _column_exists(conn, table, column)
        report.add("INFO", "(0002/0003)", f"{table}.{column} {'present' if present else 'absent'}")

    # ---------------------------------------------------------------- 0003
    org_members_exists = await _table_exists(conn, "org_members")
    idx = await _rows(
        conn,
        "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = current_schema() "
        "AND indexname IN ('ix_processing_jobs_entity', 'ix_org_members_user_id')",
    )
    compat["0003_index_names_taken"] = idx
    user_idx = await _rows(
        conn,
        "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() "
        "AND tablename = 'org_members' AND indexdef ~ '\\(user_id[,)]'",
    )
    if org_members_exists and not user_idx:
        report.add(
            "WARN",
            "(0003)",
            "org_members has no index leading with user_id: 0003 would run a NON-concurrent "
            "CREATE INDEX on a platform table (brief write lock)",
        )
    for row in idx:
        report.add("INFO", "(0003)", f"index name already used: {row['indexdef']}")

    # ---------------------------------------------------------------- 0004
    gw_role = await _rows(
        conn,
        "SELECT rolname, rolcanlogin, rolsuper, rolbypassrls FROM pg_roles "
        "WHERE rolname = 'ocular_gateway'",
    )
    compat["ocular_gateway_role"] = gw_role[0] if gw_role else None
    if gw_role:
        r = gw_role[0]
        level = "FAIL" if (r["rolcanlogin"] or r["rolsuper"] or r["rolbypassrls"]) else "WARN"
        report.add(
            level,
            "(0004)",
            f"role ocular_gateway already exists (login={r['rolcanlogin']}, "
            f"super={r['rolsuper']}, bypassrls={r['rolbypassrls']}) — 0004 would reuse it as-is",
        )
    elif not (role["rolsuper"] or role["rolcreaterole"]):
        report.add(
            "FAIL",
            "(0004)",
            f"connected role `{role['rolname']}` lacks CREATEROLE: "
            "0004 cannot create ocular_gateway",
        )
    not_owned = [o["table"] for o in owners if not o["is_owner_member"] and not role["rolsuper"]]
    if not_owned:
        report.add(
            "FAIL",
            "(0004)",
            f"connected role does not own {not_owned}: ENABLE RLS / CREATE POLICY would fail",
        )

    funcs = await _rows(
        conn,
        "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
        "WHERE n.nspname = current_schema() AND p.proname = ANY(:f)",
        f=list(GATEWAY_FUNCTIONS),
    )
    for f in funcs:
        report.add("WARN", "(0004)", f"function {f['proname']}() already exists (0004 replaces it)")

    policies = await _rows(
        conn,
        """
        SELECT tablename, policyname, permissive, array_to_string(roles, ',') AS roles, cmd,
               qual, with_check
        FROM pg_policies WHERE schemaname = current_schema() AND tablename = ANY(:t)
        ORDER BY tablename, policyname
        """,
        t=list(PIPELINE_TABLES),
    )
    compat["policies"] = policies
    for p in policies:
        roles = set((p["roles"] or "").split(","))
        applies_to_gateway = bool(roles & {"public", "ocular_gateway"})
        if p["permissive"] == "RESTRICTIVE" and applies_to_gateway:
            report.add(
                "FAIL",
                p["tablename"],
                f"RESTRICTIVE policy `{p['policyname']}` applies to PUBLIC — it would also "
                "restrict ocular_gateway (AND-ed with the gateway policies)",
            )
        if p["policyname"].startswith("ocular_gateway_"):
            report.add(
                "WARN", p["tablename"], f"policy `{p['policyname']}` exists (0004 drops/recreates)"
            )
        body = f"{p['qual'] or ''} {p['with_check'] or ''}"
        if "public" in roles and p["permissive"] == "PERMISSIVE":
            report.add(
                "WARN",
                p["tablename"],
                f"PERMISSIVE policy `{p['policyname']}` ({p['cmd']}) is granted TO PUBLIC — it "
                "is OR-ed into ocular_gateway's access: review `" + body.strip()[:160] + "`",
            )

    grants = await _rows(
        conn,
        """
        SELECT table_name, string_agg(privilege_type, ',' ORDER BY privilege_type) AS privileges
        FROM information_schema.role_table_grants
        WHERE table_schema = current_schema() AND grantee = 'PUBLIC' AND table_name = ANY(:t)
        GROUP BY table_name
        """,
        t=list(PIPELINE_TABLES),
    )
    for g in grants:
        report.add(
            "WARN",
            g["table_name"],
            f"privileges granted to PUBLIC: {g['privileges']} (ocular_gateway would inherit them)",
        )


async def profile_data(conn: AsyncConnection, report: Report) -> None:
    """Aggregates only (counts per category). No identifiers, tokens or PHI."""
    profile: dict[str, Any] = {}
    report.profile = profile

    async def dist(table: str, column: str) -> list[dict[str, Any]] | None:
        if not await _column_exists(conn, table, column):
            return None
        return await _rows(
            conn,
            f"SELECT {column}::text AS value, count(*) AS n FROM {table} "  # noqa: S608
            f"GROUP BY 1 ORDER BY 2 DESC",
        )

    profile["org_members.role"] = await dist("org_members", "role")
    profile["connectors.status"] = await dist("connectors", "status")
    profile["connector_credentials.status"] = await dist("connector_credentials", "status")
    profile["connector_credentials.scope"] = await dist("connector_credentials", "scope")
    profile["ingestion_sessions.status"] = await dist("ingestion_sessions", "status")
    profile["processing_jobs.status"] = await dist("processing_jobs", "status")
    profile["processing_jobs.type"] = await dist("processing_jobs", "type")

    if await _table_exists(conn, "org_members"):
        profile["org_members.summary"] = (
            await _rows(
                conn,
                """
                SELECT count(*) AS memberships,
                       count(DISTINCT user_id) AS users,
                       count(DISTINCT organization_id) AS organizations,
                       count(*) FILTER (WHERE role IS NULL) AS null_roles,
                       (SELECT count(*) FROM (SELECT user_id FROM org_members GROUP BY user_id
                                              HAVING count(*) > 1) m) AS multi_org_users
                FROM org_members
                """,
            )
        )[0]
        roles = {r["value"] for r in profile["org_members.role"] or [] if r["value"]}
        if not profile["org_members.summary"]["memberships"]:
            report.add("WARN", "org_members", "table is empty: the Admin API has no administrators")
        elif not roles & DEFAULT_ADMIN_ROLES:
            report.add(
                "FAIL",
                "org_members",
                f"no membership has role {sorted(DEFAULT_ADMIN_ROLES)} (found {sorted(roles)}): "
                "with the default ADMIN_ALLOWED_ROLES nobody could use the Admin API",
            )
        if profile["org_members.summary"]["multi_org_users"]:
            report.add(
                "INFO",
                "org_members",
                "some users belong to several organizations → Admin API needs X-Organization-ID",
            )

    if await _table_exists(conn, "processing_jobs") and await _table_exists(
        conn, "ingestion_sessions"
    ):
        profile["consistency"] = (
            await _rows(
                conn,
                """
                SELECT
                  (SELECT count(*) FROM ingestion_sessions s WHERE s.status = 'processing'
                     AND NOT EXISTS (SELECT 1 FROM processing_jobs j
                                     WHERE j.entity_type = 'ingestion_session'
                                       AND j.entity_id::text = s.id::text
                                       AND j.type = 'dicom_validation'))
                    AS processing_without_job,
                  (SELECT count(*) FROM (SELECT entity_id FROM processing_jobs
                                         WHERE entity_type = 'ingestion_session'
                                           AND type = 'dicom_validation'
                                         GROUP BY entity_id HAVING count(*) > 1) d)
                    AS sessions_with_several_jobs,
                  (SELECT count(*) FROM ingestion_sessions WHERE idempotency_key IS NULL)
                    AS sessions_without_idempotency_key
                """,
            )
        )[0]
    unknown_status = [
        r["value"]
        for r in profile.get("ingestion_sessions.status") or []
        if r["value"] not in {st.value for st in IngestionStatus}
    ]
    if unknown_status:
        report.add(
            "WARN",
            "ingestion_sessions",
            f"status values unknown to the state machine: {unknown_status} (cannot transition)",
        )
    legacy_scopes = [
        r for r in profile.get("connector_credentials.scope") or [] if r["value"] == "ingest"
    ]
    if legacy_scopes:
        report.add(
            "INFO",
            "connector_credentials",
            f"{legacy_scopes[0]['n']} credential(s) use legacy scope 'ingest' "
            "(need LEGACY_INGEST_SCOPE_ENABLED=true until reissued)",
        )


def render_compat_markdown(report: Report) -> list[str]:
    out = ["", "## Compatibilidade com migrations 0001-0004", ""]
    c = report.compat
    if not c:
        return []
    r = c["connected_role"]
    out += [
        f"- PostgreSQL: `{c['server_version']}`",
        f"- Role conectada: `{r['rolname']}` · super={r['rolsuper']}"
        f" · createrole={r['rolcreaterole']} · bypassrls={r['rolbypassrls']}",
        f"- `gateway_alembic_version`: {'existe' if c['alembic_version_table'] else 'ausente'}",
        f"- Role `ocular_gateway`: {c['ocular_gateway_role'] or 'não existe'}",
        "",
        "Donos das tabelas:",
        "",
    ]
    out += [
        f"- `{o['table']}` → `{o['owner']}`"
        f" (role conectada é membro do dono: {o['is_owner_member']})"
        for o in c["table_owners"]
    ]
    out += [
        "",
        "Policies existentes (todas):",
        "",
        "| Tabela | Policy | Tipo | Roles | Cmd | USING | CHECK |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for p in c["policies"]:
        using = (p["qual"] or "").replace("|", "\\|").replace("\n", " ")
        check = (p["with_check"] or "").replace("|", "\\|").replace("\n", " ")
        out.append(
            f"| `{p['tablename']}` | `{p['policyname']}` | {p['permissive']} | {p['roles']} "
            f"| {p['cmd']} | `{using}` | `{check}` |"
        )
    prof = report.profile
    if prof:
        out += ["", "## Perfil de dados (somente agregados)", ""]
        for key, rows in prof.items():
            if isinstance(rows, list):
                values = ", ".join(f"`{x['value']}`: {x['n']}" for x in rows) or "(vazio)"
                out.append(f"- **{key}**: {values}")
            elif isinstance(rows, dict):
                out.append(f"- **{key}**: " + ", ".join(f"{k}={v}" for k, v in rows.items()))
            else:
                out.append(f"- **{key}**: coluna/tabela ausente")
    return out
