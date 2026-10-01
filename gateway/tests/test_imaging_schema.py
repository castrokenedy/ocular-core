"""Migration 0005 (Imaging Core): reproducible schema, tenant uniqueness, grants."""

from __future__ import annotations

from importlib import import_module

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.conftest import Seeder

imaging_migration = import_module("migrations.versions.0005_imaging_core")


async def test_fresh_database_has_the_imaging_tables_and_unique_indexes(seed: Seeder) -> None:
    indexes = {
        r["indexname"]: r["indexdef"]
        for r in await seed.fetch(
            "SELECT indexname, indexdef FROM pg_indexes WHERE tablename LIKE 'imaging_%'"
        )
    }
    assert "(organization_id, study_instance_uid)" in indexes["imaging_studies_uid_uniq"]
    assert "(organization_id, series_instance_uid)" in indexes["imaging_series_uid_uniq"]
    assert "(organization_id, sop_instance_uid)" in indexes["imaging_instances_sop_uniq"]
    for name in (
        "imaging_studies_uid_uniq",
        "imaging_series_uid_uniq",
        "imaging_instances_sop_uniq",
    ):
        assert indexes[name].startswith("CREATE UNIQUE INDEX") and " WHERE " not in indexes[name]
    columns = {
        r["column_name"]
        for r in await seed.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'imaging_instances'"
        )
    }
    assert {"sha256", "size_bytes", "storage_path", "storage_status", "storage_provider"} <= columns


async def test_statements_are_no_ops_on_existing_tables(db: AsyncEngine, seed: Seeder) -> None:
    """On Supabase the tables already exist: re-running 0005 must not alter/drop data."""
    org = await seed.organization("keep")
    await seed.execute(
        "INSERT INTO imaging_studies (organization_id, study_instance_uid) VALUES (:o, '1.2.3')",
        o=org,
    )
    async with db.begin() as conn:
        for statement in imaging_migration.STATEMENTS:
            await conn.execute(text(statement))
    assert await seed.fetch("SELECT study_instance_uid FROM imaging_studies") == [
        {"study_instance_uid": "1.2.3"}
    ]


async def test_gateway_role_cannot_delete_imaging_rows(seed: Seeder) -> None:
    grants = await seed.fetch(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE grantee = 'ocular_gateway' AND table_name LIKE 'imaging_%'"
    )
    privileges = {(g["table_name"], g["privilege_type"]) for g in grants}
    for table in ("imaging_studies", "imaging_series", "imaging_instances"):
        assert (table, "SELECT") in privileges and (table, "INSERT") in privileges
        assert (table, "DELETE") not in privileges and (table, "TRUNCATE") not in privileges
    policies = await seed.fetch(
        "SELECT tablename, cmd FROM pg_policies WHERE 'ocular_gateway' = ANY(roles) "
        "AND tablename IN ('imaging_studies', 'imaging_series', 'imaging_instances', "
        "'imaging_derivatives', 'imaging_workers')"
    )
    by_table: dict[str, set[str]] = {}
    for row in policies:
        by_table.setdefault(row["tablename"], set()).add(row["cmd"])
    for table in ("imaging_studies", "imaging_series", "imaging_instances"):  # migration 0005
        assert by_table[table] == {"SELECT", "INSERT", "UPDATE"}, table
    # migration 0006: the HTTP gateway only reads derivatives and worker heartbeats
    assert by_table["imaging_derivatives"] == {"SELECT"}
    assert by_table["imaging_workers"] == {"SELECT"}
