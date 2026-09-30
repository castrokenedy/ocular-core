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
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.database import create_engine, create_sessionmaker
from app.core.security import generate_connector_token
from app.dicom import DicomInspection, ValidationStatus, inspect_file
from app.domain.connectors.scopes import DEFAULT_CONNECTOR_SCOPES, format_scopes
from app.models import Connector, ConnectorCredential, Organization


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
    args = parser.parse_args(argv)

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


if __name__ == "__main__":
    raise SystemExit(main())
