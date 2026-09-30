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
"""

from __future__ import annotations

import argparse
import asyncio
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
    StorageIntegrityError,
    StorageUnavailableError,
)
from app.models import Connector, ConnectorCredential, Organization
from app.services.dicom_ingestion import DicomIngestionService
from app.services.imaging_query import get_study_tree
from app.storage import ObjectStorageProvider
from app.storage.factory import build_storage_provider

# Fixed id of the development organization used by `ingest-dicom` without --org-id.
LOCAL_LAB_ORG_ID = uuid.UUID("0c0de000-0000-4000-8000-00000000001a")
LOCAL_LAB_ORG_NAME = "OCULAR Local Lab (development)"

EXIT_OK, EXIT_INVALID, EXIT_CONFLICT, EXIT_STORAGE = 0, 2, 4, 5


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
    args = parser.parse_args(argv)
    if args.command in {"ingest-dicom", "show-study", "reconcile-imaging"}:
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
    if args.command == "reconcile-imaging":
        code, report = asyncio.run(
            reconcile_imaging(args.org_id, timedelta(minutes=args.older_than_minutes))
        )
        _write_json(report)
        return code
    if args.command == "create-dev-connector":
        result = asyncio.run(create_dev_connector(args.org_name, args.org_id, args.connector_name))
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
        sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(_render_text(report))
    return 2 if inspection.validation.status is ValidationStatus.INVALID else 0


def _write_json(report: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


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
        service = DicomIngestionService(
            create_sessionmaker(engine),
            storage or build_storage_provider(settings),
            verify_readback=settings.storage_verify_readback,
            processing_job_max_attempts=settings.processing_job_max_attempts,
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


if __name__ == "__main__":
    raise SystemExit(main())
