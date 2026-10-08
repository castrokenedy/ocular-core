"""Development tooling.

python -m app.cli create-dev-connector --org-name "Clínica Demo"
    Issues a connector + credential directly in the database and prints the
    token ONCE. Production issuance belongs to the Admin API, so this command
    refuses to run in staging/production.

python -m app.cli inspect-dicom FILE [--json] [--show-phi]
    Read-only inspection of a local DICOM file: validation, UIDs, modality,
    equipment, dimensions, frames, SHA-256. PHI is NOT printed unless
    --show-phi is given (refused in staging/production).
    Exit code: 0 valid (with or without warnings), 2 invalid.

python -m app.cli generate-test-dicom FILE [--frames N] [--uids-from OTHER.dcm --pixel-seed N]
    Writes a synthetic DICOM (fictitious identity, fresh UIDs). With --uids-from
    and a different --pixel-seed it produces "same SOPInstanceUID, different
    content" (conflict demo).

python -m app.cli ingest-dicom FILE [--org-id UUID] [--connector-id UUID]
    Persists the original (object storage) + Study/Series/Instance through
    DicomIngestionService — the same service any other entry point uses.
    Without --org-id the Local Lab organization is used (created on demand).
    Development/test only. Output has no PHI.
    Exit code: 0 stored/duplicate, 2 invalid, 4 conflict, 5 storage error.

python -m app.cli show-study STUDY_ID [--org-id UUID] [--verify-storage]
    Study -> Series -> Instance -> storage object (PHI-free). --verify-storage
    streams each object back and compares its SHA-256 with the database.

python -m app.cli reconcile-imaging [--org-id UUID] [--older-than-minutes N]
    Completes `pending` intents whose object is present and verified.

python -m app.cli process-pending-imaging [--org-id UUID] [--limit N]
    Backfill: enqueue one imaging processing job per stored instance that has none
    for the current pipeline version (idempotent). The worker does the rest.

python -m app.cli process-instance INSTANCE_ID
    Development: run the imaging pipeline for one instance synchronously (same
    service the worker uses). Idempotent.

python -m app.cli show-derivatives INSTANCE_ID
    Derivatives and processing state of an instance (no PHI, no signed URLs).

python -m app.cli worker-status
    Imaging worker heartbeats (imaging_workers).

python -m app.cli create-dev-viewer-token [--org-id UUID] [--role clinician] [--hours 8]
    DEVELOPMENT ONLY: adds a user to org_members and prints a user JWT signed with
    ADMIN_JWT_HS256_SECRET (Local Lab) to call the Viewer/Admin API. Refused in
    staging/production and when no HS256 secret is configured.
python -m app.cli create-dev-membership --user-id UUID [--org-id UUID] [--role physician]
    DEVELOPMENT ONLY: links an identity-provider subject (the token `sub`) to an
    EXISTING organization in org_members — the OCULAR authority for organization and
    role. Idempotent; never changes an existing role. Refused in staging/production.
    Exit code: 0 created/exists, 2 invalid role, 3 organization not found, 4 other role.
python -m app.cli create-dev-patient [--org-id UUID] [--patient-id UUID] [--mrn MRN]
    DEVELOPMENT ONLY: inserts a fictitious technical patient into the Local Lab's
    patients table (on Supabase the platform owns it). Refused in staging/production.
python -m app.cli link-study-patient STUDY_ID --patient-id UUID --reason TEXT
        [--org-id UUID] [--actor NAME]
    Explicit, audited link of an UNLINKED study to a patient of the same
    organization through StudyPatientLinkService (the same service a future Admin
    API / reconciliation queue uses). Idempotent; never reassigns a linked study.
    Refused in staging/production unless PATIENT_LINK_CLI_ENABLED=true.
    Exit code: 0 linked/already_linked, 2 invalid, 3 not found, 4 conflict.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import sys
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.database import create_engine, create_sessionmaker
from app.core.logging import configure_logging
from app.core.security import generate_connector_token
from app.dicom import DicomInspection, ValidationStatus, inspect_file, sha256_file
from app.dicom.synthetic import SyntheticUids, write_test_dicom
from app.domain.connectors.scopes import DEFAULT_CONNECTOR_SCOPES, format_scopes
from app.domain.errors import (
    DicomInstanceConflict,
    DicomInvalid,
    DicomSeriesConflict,
    GatewayError,
    InvalidRequest,
    NotFound,
    PatientLinkConflict,
    StorageIntegrityError,
    StorageUnavailableError,
)
from app.models import Connector, ConnectorCredential, Organization, OrgMember, Patient
from app.services.dicom_ingestion import DicomIngestionService
from app.services.imaging_query import get_study_tree
from app.services.patient_association import (
    LinkActor,
    StudyPatientLinkService,
    candidate_provider,
)
from app.storage import ObjectStorageProvider
from app.storage.factory import build_storage_provider

# Fixed id of the development organization used by `ingest-dicom` without --org-id.
LOCAL_LAB_ORG_ID = uuid.UUID("0c0de000-0000-4000-8000-00000000001a")
LOCAL_LAB_ORG_NAME = "OCULAR Local Lab (development)"

EXIT_OK, EXIT_INVALID, EXIT_NOT_FOUND, EXIT_CONFLICT, EXIT_STORAGE = 0, 2, 3, 4, 5
# Fictitious, flagged identity of the Local Lab technical patient (never a real person).
DEV_PATIENT_NAME = "OCULAR LOCAL LAB - TECHNICAL TEST PATIENT"


async def create_dev_connector(
    org_name: str, org_id: str | None, connector_name: str, settings: Settings | None = None
) -> dict[str, str]:
    settings = settings or get_settings()
    if settings.is_production:
        raise SystemExit("create-dev-connector is disabled in staging/production.")
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            organization_id = uuid.UUID(org_id) if org_id else uuid.uuid4()
            if await session.get(Organization, organization_id) is None:
                session.add(Organization(id=organization_id, name=org_name))
                await session.flush()  # no ORM relationships: order the FK parent explicitly
            connector = Connector(
                organization_id=organization_id,
                name=connector_name,
                status="registered",
                metadata_={},
            )
            session.add(connector)
            await session.flush()
            token = generate_connector_token(settings.connector_token_prefixes[0])
            credential = ConnectorCredential(
                organization_id=organization_id,
                connector_id=connector.id,
                token_prefix=token.token_prefix,
                token_hash=token.token_hash,
                scope=format_scopes(DEFAULT_CONNECTOR_SCOPES),
                status="active",
                metadata_={},
            )
            session.add(credential)
            await session.commit()
            return {
                "organizationId": str(organization_id),
                "connectorId": str(connector.id),
                "credentialId": str(credential.id),
                "token": token.plaintext,
            }
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-dev-connector", help="Issue a dev connector token (dev only).")
    create.add_argument("--org-name", default="Clínica Demo")
    create.add_argument("--org-id", default=None)
    create.add_argument("--connector-name", default="Connector Dev")
    create.add_argument(
        "--token-file",
        type=Path,
        default=None,
        help="write the token to this file (mode 0600) instead of printing it",
    )
    create.add_argument(
        "--if-missing", action="store_true", help="with --token-file: do nothing if it exists"
    )
    inspect = sub.add_parser("inspect-dicom", help="Safe, read-only inspection of a DICOM file.")
    inspect.add_argument("file", type=Path)
    inspect.add_argument("--json", action="store_true", help="machine-readable output")
    inspect.add_argument(
        "--show-phi",
        action="store_true",
        help="DEVELOPMENT ONLY: also print patient identifiers and clinical free text",
    )
    generate = sub.add_parser("generate-test-dicom", help="Write a synthetic DICOM (no PHI).")
    generate.add_argument("file", type=Path)
    generate.add_argument("--frames", type=int, default=1)
    generate.add_argument("--pixel-seed", type=int, default=0)
    generate.add_argument("--instance-number", type=int, default=1)
    generate.add_argument(
        "--uids-from", type=Path, default=None, help="reuse Study/Series/SOP UIDs of this file"
    )
    ingest = sub.add_parser("ingest-dicom", help="Persist a DICOM original (dev/test only).")
    ingest.add_argument("file", type=Path)
    ingest.add_argument("--org-id", type=uuid.UUID, default=None)
    ingest.add_argument("--connector-id", type=uuid.UUID, default=None)
    show = sub.add_parser("show-study", help="Study -> Series -> Instance -> object (no PHI).")
    show.add_argument("study_id", type=uuid.UUID)
    show.add_argument("--org-id", type=uuid.UUID, default=LOCAL_LAB_ORG_ID)
    show.add_argument("--verify-storage", action="store_true")
    reconcile = sub.add_parser("reconcile-imaging", help="Complete verified pending intents.")
    reconcile.add_argument("--org-id", type=uuid.UUID, default=LOCAL_LAB_ORG_ID)
    reconcile.add_argument("--older-than-minutes", type=float, default=15.0)
    backfill = sub.add_parser("process-pending-imaging", help="Enqueue missing imaging jobs.")
    backfill.add_argument("--org-id", type=uuid.UUID, default=None)
    backfill.add_argument("--limit", type=int, default=1000)
    process = sub.add_parser("process-instance", help="Run the imaging pipeline now (dev).")
    process.add_argument("instance_id", type=uuid.UUID)
    derivatives_cmd = sub.add_parser("show-derivatives", help="Derivatives of an instance.")
    derivatives_cmd.add_argument("instance_id", type=uuid.UUID)
    sub.add_parser("worker-status", help="Imaging worker heartbeats.")
    viewer_token = sub.add_parser("create-dev-viewer-token", help="Dev user JWT (Local Lab).")
    viewer_token.add_argument("--org-id", type=uuid.UUID, default=None)
    viewer_token.add_argument("--role", default="clinician")
    viewer_token.add_argument("--hours", type=float, default=8.0)
    membership = sub.add_parser("create-dev-membership", help="Dev org membership for a sub.")
    membership.add_argument("--user-id", type=uuid.UUID, required=True, help="token sub")
    membership.add_argument("--org-id", type=uuid.UUID, default=LOCAL_LAB_ORG_ID)
    membership.add_argument("--role", default="physician")
    dev_patient = sub.add_parser("create-dev-patient", help="Technical test patient (dev).")
    dev_patient.add_argument("--org-id", type=uuid.UUID, default=None)
    dev_patient.add_argument("--patient-id", type=uuid.UUID, default=None)
    dev_patient.add_argument("--mrn", default=None, help="fictitious medical record number")
    link = sub.add_parser("link-study-patient", help="Explicit, audited study->patient link.")
    link.add_argument("study_id", type=uuid.UUID)
    link.add_argument("--patient-id", type=uuid.UUID, required=True)
    link.add_argument("--reason", required=True)
    link.add_argument("--org-id", type=uuid.UUID, default=LOCAL_LAB_ORG_ID)
    link.add_argument("--actor", default=None, help="operator name (default: OS user)")
    args = parser.parse_args(argv)
    if args.command in {
        "ingest-dicom",
        "show-study",
        "reconcile-imaging",
        "process-pending-imaging",
        "process-instance",
        "show-derivatives",
        "worker-status",
        "create-dev-patient",
        "create-dev-membership",
        "link-study-patient",
    }:
        _configure_cli_logging()

    if args.command == "generate-test-dicom":
        return generate_test_dicom(
            args.file,
            frames=args.frames,
            pixel_seed=args.pixel_seed,
            instance_number=args.instance_number,
            uids_from=args.uids_from,
        )
    if args.command == "ingest-dicom":
        code, report = asyncio.run(ingest_dicom(args.file, args.org_id, args.connector_id))
        _write_json(report)
        return code
    if args.command == "show-study":
        code, report = asyncio.run(
            show_study(args.study_id, args.org_id, verify_storage=args.verify_storage)
        )
        _write_json(report)
        return code
    if args.command == "process-pending-imaging":
        code, report = asyncio.run(process_pending_imaging(args.org_id, args.limit))
        _write_json(report)
        return code
    if args.command == "process-instance":
        code, report = asyncio.run(process_instance(args.instance_id))
        _write_json(report)
        return code
    if args.command == "show-derivatives":
        code, report = asyncio.run(show_derivatives(args.instance_id))
        _write_json(report)
        return code
    if args.command == "create-dev-viewer-token":
        code, report = asyncio.run(
            create_dev_viewer_token(args.org_id or LOCAL_LAB_ORG_ID, args.role, args.hours)
        )
        _write_json(report)
        return code
    if args.command == "create-dev-membership":
        code, report = asyncio.run(create_dev_membership(args.user_id, args.org_id, args.role))
        _write_json(report)
        return code
    if args.command == "create-dev-patient":
        code, report = asyncio.run(
            create_dev_patient(args.org_id or LOCAL_LAB_ORG_ID, args.patient_id, args.mrn)
        )
        _write_json(report)
        return code
    if args.command == "link-study-patient":
        code, report = asyncio.run(
            link_study_patient(args.org_id, args.study_id, args.patient_id, args.reason, args.actor)
        )
        _write_json(report)
        return code
    if args.command == "worker-status":
        code, report = asyncio.run(worker_status())
        _write_json(report)
        return code
    if args.command == "reconcile-imaging":
        code, report = asyncio.run(
            reconcile_imaging(args.org_id, timedelta(minutes=args.older_than_minutes))
        )
        _write_json(report)
        return code
    if args.command == "create-dev-connector":
        if args.token_file is not None and args.if_missing and args.token_file.exists():
            sys.stderr.write("Token file already exists; nothing issued.\n")
            return 0
        result = asyncio.run(create_dev_connector(args.org_name, args.org_id, args.connector_name))
        if args.token_file is not None:
            write_token_file(args.token_file, result.pop("token"))
            sys.stdout.write(json.dumps({**result, "tokenFile": str(args.token_file)}, indent=2))
            sys.stdout.write("\n")
            return 0
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
        sys.stderr.write("The token above is shown only once and is not stored in plaintext.\n")
        return 0
    if args.command == "inspect-dicom":
        return inspect_dicom(args.file, as_json=args.json, show_phi=args.show_phi)
    return 0


def inspection_report(inspection: DicomInspection, *, show_phi: bool) -> dict[str, Any]:
    report: dict[str, Any] = {
        "file": {"sha256": inspection.sha256, "size_bytes": inspection.size_bytes},
        "validation": inspection.validation.to_dict(),
    }
    if inspection.metadata is not None:
        report.update(inspection.metadata.safe_summary())
        if show_phi:
            report["sensitive"] = inspection.metadata.sensitive()
    return report


def _render_text(report: dict[str, Any]) -> str:
    validation = report["validation"]
    ids = report.get("identifiers", {})
    series = report.get("series", {})
    equipment = report.get("equipment", {})
    image = report.get("image", {})
    has_dims = image.get("rows") is not None and image.get("columns") is not None
    dims = f"{image['columns']}x{image['rows']}" if has_dims else "n/a"
    frames = (image.get("number_of_frames") or 1) if image else "n/a"
    rows = [
        ("validation", validation["status"]),
        ("StudyInstanceUID", ids.get("study_instance_uid")),
        ("SeriesInstanceUID", ids.get("series_instance_uid")),
        ("SOPInstanceUID", ids.get("sop_instance_uid")),
        ("SOPClassUID", ids.get("sop_class_uid")),
        ("TransferSyntaxUID", ids.get("transfer_syntax_uid")),
        ("Modality", series.get("modality")),
        ("Laterality", series.get("laterality")),
        ("Manufacturer", equipment.get("manufacturer")),
        ("Model", equipment.get("manufacturer_model_name")),
        ("Dimensions (WxH)", dims),
        ("Frames", frames),
        ("Photometric", image.get("photometric_interpretation")),
        (
            "Bits alloc/stored",
            f"{image['bits_allocated']}/{image.get('bits_stored')}"
            if image.get("bits_allocated") is not None
            else None,
        ),
        ("SHA256", report["file"]["sha256"]),
        ("Size (bytes)", report["file"]["size_bytes"]),
    ]
    lines = [f"{label:<20}{'-' if value is None else value}" for label, value in rows]
    lines += [f"  [{i['severity']}] {i['code']}: {i['message']}" for i in validation["issues"]]
    if "sensitive" in report:
        lines.append("--- SENSITIVE (PHI) ---")
        for group in report["sensitive"].values():
            lines += [f"{key:<20}{value}" for key, value in group.items()]
    return "\n".join(lines) + "\n"


def inspect_dicom(path: Path, *, as_json: bool, show_phi: bool) -> int:
    if show_phi:
        environment = os.environ.get("OCULAR_ENV", "production").lower()
        if environment in {"production", "staging"}:
            sys.stderr.write("--show-phi is disabled in staging/production (set OCULAR_ENV).\n")
            return 3
        sys.stderr.write(
            "WARNING: --show-phi prints Protected Health Information. "
            "Do not copy it into tickets, chats or logs.\n"
        )
    inspection = inspect_file(path)
    report = inspection_report(inspection, show_phi=show_phi)
    if as_json:
        sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n")
    else:
        sys.stdout.write(_render_text(report))
    return 2 if inspection.validation.status is ValidationStatus.INVALID else 0


def write_token_file(path: Path, token: str) -> None:
    """Dev bootstrap (Local Lab): hand the token to the connector through a file
    readable only by the owner — never printed, never logged."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        handle.write(token + "\n")


def _write_json(report: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n")


def _configure_cli_logging() -> None:
    """Structured logs (no PHI) on stderr; stdout carries only the JSON result."""
    settings = get_settings()
    configure_logging(
        service=f"{settings.service_name}-cli",
        environment=settings.environment.value,
        level=settings.log_level,
        fmt=settings.log_format,
        stream=sys.stderr,
    )


def _refuse_production(settings: Settings, command: str) -> None:
    if settings.is_production:
        raise SystemExit(f"{command} is a development tool; disabled in staging/production.")


# ------------------------------------------------------------ imaging (Local Lab)


def generate_test_dicom(
    path: Path,
    *,
    frames: int = 1,
    pixel_seed: int = 0,
    instance_number: int = 1,
    uids_from: Path | None = None,
) -> int:
    uids = SyntheticUids.from_file(uids_from) if uids_from else None
    written = write_test_dicom(
        path, uids=uids, frames=frames, pixel_seed=pixel_seed, instance_number=instance_number
    )
    sha256, size = sha256_file(path)
    _write_json(
        {
            "file": str(path),
            "synthetic": True,
            "study_instance_uid": written.study_instance_uid,
            "series_instance_uid": written.series_instance_uid,
            "sop_instance_uid": written.sop_instance_uid,
            "sha256": sha256,
            "size_bytes": size,
        }
    )
    return EXIT_OK


async def _ensure_local_lab_org(settings: Settings) -> None:
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            if await session.get(Organization, LOCAL_LAB_ORG_ID) is None:
                session.add(Organization(id=LOCAL_LAB_ORG_ID, name=LOCAL_LAB_ORG_NAME))
                await session.commit()
    finally:
        await engine.dispose()


def _error_report(exc: GatewayError, **extra: Any) -> dict[str, Any]:
    return {"status": "error", "code": exc.code.value, "message": exc.message, **extra}


async def ingest_dicom(
    path: Path,
    organization_id: uuid.UUID | None,
    connector_id: uuid.UUID | None = None,
    *,
    settings: Settings | None = None,
    storage: ObjectStorageProvider | None = None,
) -> tuple[int, dict[str, Any]]:
    """CLI adapter over DicomIngestionService (the pipeline itself lives there)."""
    settings = settings or get_settings()
    _refuse_production(settings, "ingest-dicom")
    if organization_id is None:
        await _ensure_local_lab_org(settings)
        organization_id = LOCAL_LAB_ORG_ID
    engine = create_engine(settings)
    try:
        sessions = create_sessionmaker(engine)
        service = DicomIngestionService(
            sessions,
            storage or build_storage_provider(settings),
            verify_readback=settings.storage_verify_readback,
            processing_job_max_attempts=settings.processing_job_max_attempts,
            candidate_provider=candidate_provider(settings, sessions),
        )
        try:
            outcome = await service.ingest_file(path, organization_id, connector_id=connector_id)
        except DicomInvalid as exc:
            return EXIT_INVALID, _error_report(exc, issue_codes=exc.issue_codes)
        except DicomInstanceConflict as exc:
            report = _error_report(exc, instance_id=exc.instance_id, reason=exc.reason)
            return EXIT_CONFLICT, {**report, "status": "conflict"}
        except DicomSeriesConflict as exc:
            return EXIT_CONFLICT, {**_error_report(exc), "status": "conflict"}
        except (StorageUnavailableError, StorageIntegrityError) as exc:
            return EXIT_STORAGE, _error_report(exc)
        return EXIT_OK, outcome.to_dict()
    finally:
        await engine.dispose()


async def show_study(
    study_id: uuid.UUID,
    organization_id: uuid.UUID,
    *,
    verify_storage: bool = False,
    settings: Settings | None = None,
    storage: ObjectStorageProvider | None = None,
) -> tuple[int, dict[str, Any]]:
    settings = settings or get_settings()
    _refuse_production(settings, "show-study")
    verifier = (storage or build_storage_provider(settings)) if verify_storage else None
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            tree = await get_study_tree(session, organization_id, study_id, storage=verifier)
            report = tree.to_dict() if tree is not None else None
            await session.commit()
    finally:
        await engine.dispose()
    if report is None:
        return 1, {"status": "not_found", "study_id": str(study_id)}
    return EXIT_OK, report


async def reconcile_imaging(
    organization_id: uuid.UUID,
    older_than: timedelta,
    *,
    settings: Settings | None = None,
    storage: ObjectStorageProvider | None = None,
) -> tuple[int, dict[str, Any]]:
    settings = settings or get_settings()
    _refuse_production(settings, "reconcile-imaging")
    engine = create_engine(settings)
    try:
        service = DicomIngestionService(
            create_sessionmaker(engine),
            storage or build_storage_provider(settings),
            processing_job_max_attempts=settings.processing_job_max_attempts,
        )
        report = await service.reconcile_pending(organization_id, older_than=older_than)
    finally:
        await engine.dispose()
    return EXIT_OK, report.to_dict()


# ------------------------------------------------------------ imaging processing (Sprint 04E-A)


async def process_pending_imaging(
    organization_id: uuid.UUID | None, limit: int = 1000, *, settings: Settings | None = None
) -> tuple[int, dict[str, Any]]:
    from app.imaging.vocabulary import PIPELINE_VERSION
    from app.workers.queue import enqueue_missing_imaging_jobs

    settings = settings or get_settings()
    _refuse_production(settings, "process-pending-imaging")
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            created = await enqueue_missing_imaging_jobs(
                session,
                pipeline_version=PIPELINE_VERSION,
                max_attempts=settings.processing_job_max_attempts,
                organization_id=organization_id,
                limit=limit,
            )
            await session.commit()
    finally:
        await engine.dispose()
    return EXIT_OK, {"jobs_created": created, "pipeline_version": PIPELINE_VERSION}


async def _instance_org(session: Any, instance_id: uuid.UUID) -> uuid.UUID | None:
    from sqlalchemy import select

    from app.models import ImagingInstance

    org: uuid.UUID | None = (
        await session.execute(
            select(ImagingInstance.organization_id).where(ImagingInstance.id == instance_id)
        )
    ).scalar_one_or_none()
    return org


async def process_instance(
    instance_id: uuid.UUID,
    *,
    settings: Settings | None = None,
    storage: ObjectStorageProvider | None = None,
) -> tuple[int, dict[str, Any]]:
    from app.imaging.pipeline import ImagingPipeline
    from app.services.imaging_processing import ImagingProcessingService
    from app.worker import render_settings

    settings = settings or get_settings()
    _refuse_production(settings, "process-instance")
    engine = create_engine(settings)
    try:
        sessions = create_sessionmaker(engine)
        async with sessions() as session:
            org = await _instance_org(session, instance_id)
        if org is None:
            return 1, {"status": "not_found", "instance_id": str(instance_id)}
        service = ImagingProcessingService(
            sessions,
            storage or build_storage_provider(settings),
            ImagingPipeline(render_settings(settings)),
        )
        outcome = await service.process_instance(org, instance_id, correlation_id="cli")
    finally:
        await engine.dispose()
    return (EXIT_STORAGE if outcome.retryable else EXIT_OK), {
        "instance_id": str(instance_id),
        "status": outcome.status.value,
        "error_code": outcome.error_code,
        "retryable": outcome.retryable,
        "derivatives_created": outcome.derivatives_created,
        "derivative_ids": [str(d) for d in outcome.derivative_ids],
    }


async def show_derivatives(
    instance_id: uuid.UUID, *, settings: Settings | None = None
) -> tuple[int, dict[str, Any]]:
    from sqlalchemy import select

    from app.imaging.vocabulary import instance_processing_status
    from app.models import ImagingDerivative, ImagingInstance

    settings = settings or get_settings()
    _refuse_production(settings, "show-derivatives")
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            instance = await session.get(ImagingInstance, instance_id)
            rows = list(
                (
                    await session.scalars(
                        select(ImagingDerivative)
                        .where(ImagingDerivative.instance_id == instance_id)
                        .order_by(
                            ImagingDerivative.pipeline_version, ImagingDerivative.derivative_type
                        )
                    )
                ).all()
            )
    finally:
        await engine.dispose()
    if instance is None:
        return 1, {"status": "not_found", "instance_id": str(instance_id)}
    metadata = instance.processing_metadata or {}
    return EXIT_OK, {
        "instance_id": str(instance.id),
        "source_sha256": instance.sha256,
        "processing_status": instance_processing_status(
            instance.storage_status, instance.processing_status
        ).value,
        "classification": instance.processing_classification,
        "error_code": instance.processing_error_code,
        "pipeline_version": instance.processing_pipeline_version,
        "frame_manifest": metadata.get("frame_manifest"),
        "warnings": metadata.get("warnings"),
        "derivatives": [
            {
                "id": str(d.id),
                "type": d.derivative_type,
                "mime_type": d.mime_type,
                "width": d.width,
                "height": d.height,
                "frame_index": d.frame_index,
                "size_bytes": d.size_bytes,
                "derivative_sha256": d.derivative_sha256,
                "source_sha256": d.source_sha256,
                "pipeline": d.pipeline_name,
                "pipeline_version": d.pipeline_version,
                "renderer_version": d.renderer_version,
                "storage_key": d.storage_key,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ],
    }


async def worker_status(*, settings: Settings | None = None) -> tuple[int, dict[str, Any]]:
    from sqlalchemy import text

    settings = settings or get_settings()
    engine = create_engine(settings)
    try:
        async with engine.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT worker_id, hostname, pipeline_version, status, jobs_processed, "
                        "started_at, last_heartbeat_at, "
                        "extract(epoch FROM now() - last_heartbeat_at) AS heartbeat_age_seconds "
                        "FROM imaging_workers ORDER BY last_heartbeat_at DESC"
                    )
                )
            ).all()
    finally:
        await engine.dispose()
    return EXIT_OK, {
        "workers": [
            {**dict(r._mapping), "heartbeat_age_seconds": round(float(r.heartbeat_age_seconds), 1)}
            for r in rows
        ]
    }


async def create_dev_viewer_token(
    organization_id: uuid.UUID, role: str, hours: float, *, settings: Settings | None = None
) -> tuple[int, dict[str, Any]]:
    import time

    import jwt

    from app.models import OrgMember

    settings = settings or get_settings()
    _refuse_production(settings, "create-dev-viewer-token")
    if settings.admin_jwt_hs256_secret is None or not settings.admin_jwt_issuer:
        raise SystemExit("ADMIN_JWT_ISSUER and ADMIN_JWT_HS256_SECRET are required (dev only).")
    user_id = uuid.uuid4()
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            if await session.get(Organization, organization_id) is None:
                session.add(Organization(id=organization_id, name=LOCAL_LAB_ORG_NAME))
                await session.flush()
            session.add(OrgMember(organization_id=organization_id, user_id=user_id, role=role))
            await session.commit()
    finally:
        await engine.dispose()
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": settings.admin_jwt_issuer,
            "aud": settings.admin_jwt_audience,
            "iat": now,
            "exp": now + int(hours * 3600),
        },
        settings.admin_jwt_hs256_secret.get_secret_value(),
        algorithm="HS256",
    )
    return EXIT_OK, {
        "organization_id": str(organization_id),
        "user_id": str(user_id),
        "role": role,
        "expires_in_hours": hours,
        "token": token,
    }


# ------------------------------------------------------------ identity (dev)


async def create_dev_membership(
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    role: str,
    *,
    settings: Settings | None = None,
) -> tuple[int, dict[str, Any]]:
    """Local Lab only. The identity provider says WHO (sub); OCULAR says WHERE and WHAT."""
    from sqlalchemy import select

    settings = settings or get_settings()
    _refuse_production(settings, "create-dev-membership")
    role = role.strip().lower()
    known_roles = {*settings.viewer_allowed_roles, *settings.admin_allowed_roles}
    report: dict[str, Any] = {
        "organization_id": str(organization_id),
        "user_id": str(user_id),
        "role": role,
    }
    if role not in known_roles:
        return EXIT_INVALID, {**report, "status": "invalid_role", "allowed": sorted(known_roles)}
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            if await session.get(Organization, organization_id) is None:
                return EXIT_NOT_FOUND, {**report, "status": "organization_not_found"}
            existing = await session.scalar(
                select(OrgMember).where(
                    OrgMember.organization_id == organization_id, OrgMember.user_id == user_id
                )
            )
            if existing is not None:
                if existing.role != role:  # never change a role silently
                    return EXIT_CONFLICT, {
                        **report,
                        "status": "conflict_other_role",
                        "existing_role": existing.role,
                    }
                return EXIT_OK, {**report, "status": "exists"}
            session.add(OrgMember(organization_id=organization_id, user_id=user_id, role=role))
            await session.commit()
    finally:
        await engine.dispose()
    return EXIT_OK, {**report, "status": "created"}


# ------------------------------------------------------------ patient association


async def create_dev_patient(
    organization_id: uuid.UUID,
    patient_id: uuid.UUID | None,
    mrn: str | None,
    *,
    settings: Settings | None = None,
) -> tuple[int, dict[str, Any]]:
    """Local Lab only. `--patient-id` mirrors the id the frontend opens."""
    settings = settings or get_settings()
    _refuse_production(settings, "create-dev-patient")
    patient_id = patient_id or uuid.uuid4()
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as session:
            if await session.get(Organization, organization_id) is None:
                session.add(Organization(id=organization_id, name=LOCAL_LAB_ORG_NAME))
                await session.flush()
            existing = await session.get(Patient, patient_id)
            if existing is None:
                session.add(
                    Patient(
                        id=patient_id,
                        organization_id=organization_id,
                        name=DEV_PATIENT_NAME,
                        medical_record_number=mrn,
                        status="active",
                    )
                )
                await session.commit()
            elif existing.organization_id != organization_id:
                return EXIT_CONFLICT, {"status": "conflict", "patient_id": str(patient_id)}
    finally:
        await engine.dispose()
    return EXIT_OK, {
        "status": "created" if existing is None else "exists",
        "organization_id": str(organization_id),
        "patient_id": str(patient_id),
        "medical_record_number": mrn if existing is None else existing.medical_record_number,
        "synthetic": True,
    }


def _os_user() -> str:
    try:
        return getpass.getuser()
    except (KeyError, OSError):  # container user without a passwd entry
        return "local-cli"


async def link_study_patient(
    organization_id: uuid.UUID,
    study_id: uuid.UUID,
    patient_id: uuid.UUID,
    reason: str,
    actor: str | None,
    *,
    settings: Settings | None = None,
) -> tuple[int, dict[str, Any]]:
    settings = settings or get_settings()
    if settings.is_production and not settings.patient_link_cli_enabled:
        raise SystemExit(
            "link-study-patient is disabled in staging/production "
            "(PATIENT_LINK_CLI_ENABLED=true to allow it)."
        )
    operator = (actor or _os_user()).strip()
    engine = create_engine(settings)
    try:
        service = StudyPatientLinkService(create_sessionmaker(engine))
        try:
            link = await service.link_study_to_patient(
                organization_id=organization_id,
                study_id=study_id,
                patient_id=patient_id,
                actor=LinkActor("cli", operator),
                reason=reason,
            )
        except NotFound as exc:
            return EXIT_NOT_FOUND, _error_report(exc, study_id=str(study_id))
        except PatientLinkConflict as exc:
            return EXIT_CONFLICT, _error_report(exc, study_id=str(study_id))
        except InvalidRequest as exc:
            return EXIT_INVALID, _error_report(exc)
    finally:
        await engine.dispose()
    return EXIT_OK, link.to_dict()


if __name__ == "__main__":
    raise SystemExit(main())
