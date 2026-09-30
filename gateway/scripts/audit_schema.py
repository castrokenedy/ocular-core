"""Read-only schema compatibility audit (never writes).

    DATABASE_URL=postgresql+asyncpg://... python -m scripts.audit_schema \
        [--markdown] [--output FILE]

Compares a live PostgreSQL database (e.g. the current Supabase project) with
what the Gateway expects (app.models) for:

    connectors, connector_credentials, ingestion_sessions, processing_jobs,
    event_log, audit_logs (+ org_members, organizations — used indirectly)

Checks: tables, columns, types, nullability, defaults, PK, FK, unique
constraints, indexes, CHECK constraints (incl. whether they admit every status
value the Gateway writes), RLS flags, policies, and the connected role's RLS
posture. All queries run inside a READ ONLY transaction.

Exit code: 0 no failures, 1 failures found, 2 usage error.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.types import DateTime, Float, TypeEngine, Uuid

from app.domain.connectors.status import ConnectorStatus, CredentialStatus
from app.domain.ingestion.state_machine import IngestionStatus
from app.domain.processing.jobs import JobStatus
from app.models import Base
from scripts.audit_compat import (
    check_migration_compatibility,
    profile_data,
    render_compat_markdown,
)

AUDITED_TABLES = (
    "connectors",
    "connector_credentials",
    "ingestion_sessions",
    "processing_jobs",
    "event_log",
    "audit_logs",
    "org_members",
    "organizations",
)
# Tables/columns the Gateway reads minimally or that belong to the platform.
OPTIONAL_TABLES = {"organizations"}
OPTIONAL_COLUMNS = {("org_members", "id"), ("organizations", "created_at")}
# Added by Gateway migrations — absence is expected before `alembic upgrade`.
GATEWAY_COLUMNS = {
    ("ingestion_sessions", "request_fingerprint"): "0002",
    ("processing_jobs", "correlation_id"): "0002",
    ("connector_credentials", "expires_at"): "0003",
}
# Status values the Gateway writes; a CHECK constraint must admit them.
REQUIRED_STATUS_VALUES: dict[tuple[str, str], set[str]] = {
    ("connectors", "status"): {
        ConnectorStatus.REGISTERED.value,
        ConnectorStatus.ONLINE.value,
        ConnectorStatus.DISABLED.value,
        ConnectorStatus.REVOKED.value,
    },
    ("connector_credentials", "status"): {
        CredentialStatus.ACTIVE.value,
        CredentialStatus.REVOKED.value,
    },
    ("ingestion_sessions", "status"): {s.value for s in IngestionStatus},
    ("processing_jobs", "status"): {JobStatus.QUEUED.value},
}
REQUIRED_UNIQUE = {
    "ingestion_sessions": ["organization_id", "idempotency_key"],
    "connector_credentials": ["token_hash"],
}
COMPATIBLE_TYPES: list[tuple[type[TypeEngine[Any]], set[str]]] = [
    (Uuid, {"uuid"}),
    (DateTime, {"timestamp with time zone"}),
    (Integer, {"integer", "bigint", "smallint"}),
    (Float, {"double precision", "real", "numeric"}),
    (JSONB, {"jsonb"}),
    (Text, {"text", "character varying"}),
]
_LEVEL_ORDER = {"FAIL": 0, "WARN": 1, "INFO": 2, "OK": 3}


@dataclass
class Finding:
    level: str  # OK | INFO | WARN | FAIL
    table: str
    message: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    inventory: dict[str, dict[str, Any]] = field(default_factory=dict)
    role: dict[str, Any] = field(default_factory=dict)
    compat: dict[str, Any] = field(default_factory=dict)
    profile: dict[str, Any] = field(default_factory=dict)

    def add(self, level: str, table: str, message: str) -> None:
        self.findings.append(Finding(level, table, message))

    def _messages(self, level: str) -> list[str]:
        return [f"{f.table}: {f.message}" for f in self.findings if f.level == level]

    @property
    def fail(self) -> list[str]:
        return self._messages("FAIL")

    @property
    def warn(self) -> list[str]:
        return self._messages("WARN")

    @property
    def ok(self) -> list[str]:
        return self._messages("OK")

    def counts(self) -> dict[str, int]:
        out = dict.fromkeys(_LEVEL_ORDER, 0)
        for f in self.findings:
            out[f.level] += 1
        return out

    def render(self) -> str:
        lines = [f"[{f.level:<4}] {f.table}: {f.message}" for f in self.findings]
        c = self.counts()
        lines.append(
            f"\n{c['OK']} ok, {c['INFO']} info, {c['WARN']} warnings, {c['FAIL']} failures"
        )
        return "\n".join(lines)

    def render_markdown(self) -> str:
        c = self.counts()
        out = [
            "## Resultado",
            "",
            f"- OK: {c['OK']} · INFO: {c['INFO']} · WARN: {c['WARN']} · **FAIL: {c['FAIL']}**",
            f"- Role conectada: `{self.role.get('name')}` · superuser={self.role.get('superuser')}"
            f" · bypassrls={self.role.get('bypassrls')}"
            f" · role `ocular_gateway` existe={self.role.get('ocular_gateway_exists')}",
            "",
            "## Achados",
            "",
            "| Nível | Tabela | Achado |",
            "| --- | --- | --- |",
        ]
        for f in sorted(self.findings, key=lambda x: (_LEVEL_ORDER[x.level], x.table)):
            out.append(f"| {f.level} | `{f.table}` | {_md(f.message)} |")
        out += ["", "## Inventário", ""]
        for table, inv in self.inventory.items():
            out += [f"### `{table}`", ""]
            if not inv.get("exists"):
                out += ["_não existe_", ""]
                continue
            out += [
                f"RLS habilitado: **{inv['rls']}** · FORCE RLS: {inv['force_rls']}",
                "",
                "| Coluna | Tipo | Nullable | Default |",
                "| --- | --- | --- | --- |",
            ]
            for col in inv["columns"]:
                out.append(
                    f"| `{col['name']}` | {col['type']} | {col['nullable']} "
                    f"| `{_md(col['default'] or '')}` |"
                )
            out += ["", "Constraints:", ""]
            out += [
                f"- `{con['name']}` ({con['type']}): `{_md(con['definition'])}`"
                for con in inv["constraints"]
            ]
            out += ["", "Índices:", ""]
            out += [f"- `{_md(i)}`" for i in inv["indexes"]]
            out += ["", "Policies:", ""]
            out += [
                f"- `{p['name']}` {p['command']} TO {p['roles']} USING `{_md(p['using'] or '')}`"
                f" CHECK `{_md(p['check'] or '')}`"
                for p in inv["policies"]
            ] or ["- (nenhuma)"]
            out.append("")
        out += render_compat_markdown(self)
        return "\n".join(out)


def _md(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _expected_pg_types(sa_type: TypeEngine[Any]) -> set[str] | None:
    for cls, names in COMPATIBLE_TYPES:
        if isinstance(sa_type, cls):
            return names
    return None


async def _rows(conn: AsyncConnection, sql: str, **params: Any) -> list[dict[str, Any]]:
    result = await conn.execute(text(sql), params)
    return [dict(r._mapping) for r in result]


async def _inventory(conn: AsyncConnection, table: str) -> dict[str, Any]:
    rel = await _rows(
        conn,
        """
        SELECT c.relrowsecurity AS rls, c.relforcerowsecurity AS force_rls
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND c.relname = :t AND c.relkind = 'r'
        """,
        t=table,
    )
    if not rel:
        return {"exists": False}
    columns = await _rows(
        conn,
        """
        SELECT column_name AS name, data_type AS type, is_nullable AS nullable,
               column_default AS default
        FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = :t
        ORDER BY ordinal_position
        """,
        t=table,
    )
    constraints = await _rows(
        conn,
        """
        SELECT con.conname AS name,
               CASE con.contype
                    WHEN 'p' THEN 'PK' WHEN 'f' THEN 'FK' WHEN 'u' THEN 'UNIQUE'
                    WHEN 'c' THEN 'CHECK' WHEN 'x' THEN 'EXCLUDE' ELSE con.contype::text
               END AS type,
               pg_get_constraintdef(con.oid) AS definition
        FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND c.relname = :t
        ORDER BY con.contype, con.conname
        """,
        t=table,
    )
    indexes = await _rows(
        conn,
        "SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() AND tablename = :t "
        "ORDER BY indexname",
        t=table,
    )
    unique_sets = await _rows(
        conn,
        """
        SELECT ix.indisunique AS is_unique, ix.indpred IS NOT NULL AS partial,
               array_agg(a.attname ORDER BY k.ord) AS cols
        FROM pg_index ix
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        CROSS JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS k(attnum, ord)
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
        WHERE t.relname = :t AND n.nspname = current_schema()
        GROUP BY ix.indexrelid, ix.indisunique, ix.indpred
        """,
        t=table,
    )
    policies = await _rows(
        conn,
        """
        SELECT policyname AS name, cmd AS command, array_to_string(roles, ',') AS roles,
               qual AS using, with_check AS check
        FROM pg_policies WHERE schemaname = current_schema() AND tablename = :t
        ORDER BY policyname
        """,
        t=table,
    )
    return {
        "exists": True,
        "rls": rel[0]["rls"],
        "force_rls": rel[0]["force_rls"],
        "columns": columns,
        "constraints": constraints,
        "indexes": [i["indexdef"] for i in indexes],
        "unique_sets": unique_sets,
        "policies": policies,
    }


def _check_columns(report: Report, table: str, live: dict[str, dict[str, Any]]) -> None:
    model = Base.metadata.tables.get(table)
    if model is None:
        return
    for column in model.columns:
        col = live.get(column.name)
        if col is None:
            if (table, column.name) in GATEWAY_COLUMNS:
                rev = GATEWAY_COLUMNS[(table, column.name)]
                report.add("WARN", table, f"`{column.name}` missing (added by migration {rev})")
            elif (table, column.name) in OPTIONAL_COLUMNS or table in OPTIONAL_TABLES:
                report.add("INFO", table, f"`{column.name}` missing (not required)")
            else:
                report.add("FAIL", table, f"`{column.name}` missing")
            continue
        expected = _expected_pg_types(column.type)
        if expected and col["type"] not in expected:
            report.add(
                "FAIL",
                table,
                f"`{column.name}` is `{col['type']}`, expected one of {sorted(expected)}",
            )
        if col["nullable"] == "NO" and column.nullable and col["default"] is None:
            report.add(
                "WARN",
                table,
                f"`{column.name}` is NOT NULL without default in the DB but optional in the "
                "Gateway model — inserts leaving it empty would fail",
            )
    for name in sorted(set(live) - {c.name for c in model.columns}):
        col = live[name]
        blocking = col["nullable"] == "NO" and col["default"] is None
        report.add(
            "WARN" if blocking else "INFO",
            table,
            f"extra column `{name}` ({col['type']}, nullable={col['nullable']}) unknown to the "
            "Gateway" + (" — NOT NULL without default breaks Gateway inserts" if blocking else ""),
        )


def _check_constraints(report: Report, table: str, inv: dict[str, Any]) -> None:
    kinds = {c["type"] for c in inv["constraints"]}
    has_pk = "PK" in kinds
    report.add(
        "OK" if has_pk else "FAIL", table, f"primary key {'present' if has_pk else 'missing'}"
    )

    required = REQUIRED_UNIQUE.get(table)
    if required:
        sets = inv["unique_sets"]
        label = ", ".join(required)
        if any(s["is_unique"] and not s["partial"] and list(s["cols"]) == required for s in sets):
            report.add("OK", table, f"unique ({label})")
        elif any(list(s["cols"]) == required for s in sets):
            report.add("FAIL", table, f"index on ({label}) is partial or not unique")
        else:
            report.add("FAIL", table, f"no unique index on ({label})")

    for con in inv["constraints"]:
        if con["type"] != "CHECK":
            continue
        definition: str = con["definition"]
        matched = False
        for (t, column), values in REQUIRED_STATUS_VALUES.items():
            if t != table or column not in definition:
                continue
            matched = True
            missing = sorted(v for v in values if f"'{v}'" not in definition)
            if missing:
                report.add(
                    "FAIL",
                    table,
                    f"CHECK `{con['name']}` does not admit {missing} written by the Gateway",
                )
            else:
                report.add("OK", table, f"CHECK `{con['name']}` admits all Gateway values")
        if not matched:
            report.add("INFO", table, f"CHECK `{con['name']}`: {definition}")


def _check_table(report: Report, table: str, inv: dict[str, Any]) -> None:
    if not inv["exists"]:
        report.add("WARN" if table in OPTIONAL_TABLES else "FAIL", table, "table does not exist")
        return
    report.add("OK", table, "table exists")
    _check_columns(report, table, {c["name"]: c for c in inv["columns"]})
    _check_constraints(report, table, inv)
    if not inv["rls"]:
        report.add("WARN", table, "RLS is disabled")
    gateway = [p for p in inv["policies"] if "ocular_gateway" in (p["roles"] or "")]
    report.add(
        "INFO", table, f"{len(inv['policies'])} policies ({len(gateway)} for ocular_gateway)"
    )


async def audit(conn: AsyncConnection) -> Report:
    report = Report()
    await conn.execute(text("SET TRANSACTION READ ONLY"))
    for table in AUDITED_TABLES:
        inv = await _inventory(conn, table)
        report.inventory[table] = inv
        _check_table(report, table, inv)

    role = (
        await _rows(
            conn,
            """
            SELECT current_user AS name, rolsuper AS superuser, rolbypassrls AS bypassrls,
                   EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ocular_gateway')
                       AS ocular_gateway_exists
            FROM pg_roles WHERE rolname = current_user
            """,
        )
    )[0]
    report.role = role
    rls_tables = [t for t, inv in report.inventory.items() if inv.get("exists") and inv["rls"]]
    if role["superuser"] or role["bypassrls"]:
        report.add(
            "WARN",
            "(role)",
            f"connected role `{role['name']}` bypasses RLS — fine for auditing/migrations, "
            "NOT for running the Gateway (use a member of `ocular_gateway`)",
        )
    elif rls_tables and not role["ocular_gateway_exists"]:
        report.add(
            "FAIL",
            "(role)",
            "RLS is enabled and role `ocular_gateway` does not exist: apply migration 0004",
        )
    await check_migration_compatibility(conn, report)
    await profile_data(conn, report)
    return report


def _read_env_file(path: Path) -> str | None:
    """Read DATABASE_URL from a (git-ignored) env file without echoing it."""
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "DATABASE_URL" and value.strip():
            return value.strip().strip('"').strip("'")
    return None


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.audit_schema")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--output", type=Path, help="write the report to this file (UTF-8)")
    parser.add_argument("--env-file", type=Path, help="file with DATABASE_URL=... (never echoed)")
    args = parser.parse_args(argv)
    url = _read_env_file(args.env_file) if args.env_file else os.environ.get("DATABASE_URL")
    if not url:
        sys.stderr.write("DATABASE_URL is required.\n")
        return 2
    # Belt and braces: every transaction of this session is read-only at the server.
    engine = create_async_engine(
        url,
        connect_args={
            "server_settings": {
                "default_transaction_read_only": "on",
                "application_name": "ocular-schema-audit",
                "statement_timeout": "30000",
            }
        },
    )
    try:
        async with engine.connect() as conn:
            report = await audit(conn)
            await conn.rollback()
    finally:
        await engine.dispose()
    rendered = (report.render_markdown() if args.markdown else report.render()) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.buffer.write(rendered.encode("utf-8"))
    return 1 if report.fail else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
