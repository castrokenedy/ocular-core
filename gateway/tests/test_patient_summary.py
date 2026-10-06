"""Imaging Workspace patient summary (OCULAR authority) and the patients column grants."""

from __future__ import annotations

import uuid
from datetime import date

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db_context import bind_db_context
from tests.conftest import Seeder
from tests.test_admin_api import bearer, make_jwt
from tests.test_auth import assert_error
from tests.test_dicom_ingestion import restricted_sessions  # noqa: F401 - fixture
from tests.test_viewer_api import API, get, member, viewer_client  # noqa: F401 - fixtures

SUMMARY_KEYS = {"id", "name", "medical_record_number", "dob", "sex"}
NAME = "PACIENTE TÉCNICO FICTÍCIO"  # never a real person


async def patient(seed: Seeder, org: str, **values: object) -> str:
    patient_id = str(uuid.uuid4())
    row = {
        "name": NAME,
        "mrn": "LAB-0001",
        "dob": date(1980, 2, 3),
        "sex": "F",
        "email": "never-exposed@example.test",
        "phone": "+55 00 0000-0000",
        "notes": "never exposed",
        "status": "active",
    } | values
    await seed.execute(
        "INSERT INTO patients (id, organization_id, name, medical_record_number, dob, sex,"
        " email, phone, notes, status) VALUES (:id, :org, :name, :mrn, :dob, :sex, :email,"
        " :phone, :notes, :status)",
        id=patient_id, org=org, **row,
    )  # fmt: skip
    return patient_id


async def test_summary_returns_exactly_the_five_fields(
    viewer_client: httpx.AsyncClient,  # noqa: F811
    seed: Seeder,
) -> None:
    who = await member(seed, role="physician")
    patient_id = await patient(seed, who["org"])
    body = await get(viewer_client, who, f"/patients/{patient_id}/summary")
    assert set(body) == SUMMARY_KEYS
    assert body == {
        "id": patient_id,
        "name": NAME,
        "medical_record_number": "LAB-0001",
        "dob": "1980-02-03",
        "sex": "F",
    }
    for absent in ("email", "phone", "status", "notes", "organization_id"):
        assert absent not in body
    raw = str(body)
    assert "never-exposed" not in raw and "0000-0000" not in raw


async def test_summary_nullable_fields(
    viewer_client: httpx.AsyncClient,  # noqa: F811
    seed: Seeder,
) -> None:
    who = await member(seed)
    patient_id = await patient(seed, who["org"], mrn=None, dob=None, sex=None)
    body = await get(viewer_client, who, f"/patients/{patient_id}/summary")
    assert (body["medical_record_number"], body["dob"], body["sex"]) == (None, None, None)


async def test_summary_hides_unknown_and_other_tenant_patients(
    viewer_client: httpx.AsyncClient,  # noqa: F811
    seed: Seeder,
) -> None:
    who, other = await member(seed), await member(seed)
    foreign = await patient(seed, other["org"])
    path = f"{API}/patients/{{}}/summary"
    responses = [
        await viewer_client.get(path.format(foreign), headers=bearer(who["token"])),
        await viewer_client.get(path.format(uuid.uuid4()), headers=bearer(who["token"])),
        await viewer_client.get(path.format("not-a-uuid"), headers=bearer(who["token"])),
    ]
    for response in responses:
        assert_error(response, 404, "NOT_FOUND")
        assert NAME not in response.text
    # same body for "exists elsewhere" and "does not exist": no existence oracle
    first, second = (r.json()["error"] for r in responses[:2])
    assert (first["code"], first["message"]) == (second["code"], second["message"])
    # the owner organization still sees it
    assert (await get(viewer_client, other, f"/patients/{foreign}/summary"))["id"] == foreign


async def test_summary_requires_identity_membership_and_role(
    viewer_client: httpx.AsyncClient,  # noqa: F811
    seed: Seeder,
) -> None:
    who = await member(seed)
    patient_id = await patient(seed, who["org"])
    path = f"{API}/patients/{patient_id}/summary"
    assert_error(await viewer_client.get(path), 401, "UNAUTHENTICATED")
    outsider = make_jwt(str(uuid.uuid4()))  # valid token, no membership
    assert_error(await viewer_client.get(path, headers=bearer(outsider)), 403, "FORBIDDEN")
    billing = await member(seed, role="billing")
    await seed.execute("UPDATE patients SET organization_id = :o", o=billing["org"])
    response = await viewer_client.get(path, headers=bearer(billing["token"]))
    assert_error(response, 403, "FORBIDDEN")  # role outside VIEWER_ALLOWED_ROLES
    # a client-chosen organization only selects among the user's own memberships
    response = await viewer_client.get(path, headers=bearer(who["token"], billing["org"]))
    assert_error(response, 403, "FORBIDDEN")


# ------------------------------------------------------------ database barrier (0007 + 0008)


async def test_gateway_role_reads_only_the_summary_columns(
    restricted_sessions: async_sessionmaker[AsyncSession],  # noqa: F811
    seed: Seeder,
) -> None:
    org = await seed.organization("A")
    other = await seed.organization("B")
    mine = await patient(seed, org)
    await patient(seed, other)

    async def run(sql: str) -> list[tuple[object, ...]]:
        async with restricted_sessions() as session, session.begin():
            await bind_db_context(session, organization_id=org)
            return list((await session.execute(text(sql))).tuples())

    rows = await run("SELECT id, name, medical_record_number, dob, sex FROM patients")
    assert [str(r[0]) for r in rows] == [mine]  # RLS: only the organization in context
    assert rows[0][1] == NAME
    for column in ("email", "phone", "status", "notes", "*"):
        with pytest.raises(DBAPIError, match="permission denied"):
            await run(f"SELECT {column} FROM patients")
