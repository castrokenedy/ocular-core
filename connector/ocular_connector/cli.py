"""python -m ocular_connector <command>

run                          start the connector (DIMSE + spool + sync + health)
status                       spool summary from SQLite (no PHI)
generate-test-dicom FILE     synthetic DICOM (fictitious identity, fresh UIDs)
echo --host H --port P --called-aet AET
send-dicom FILE... --host H --port P --called-aet AET [--calling-aet AET] [--no-echo]
    C-ECHO then C-STORE (development/test sender). Exit 0 only if every
    status is Success (0x0000).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ocular_connector.config import ConnectorSettings
from ocular_connector.logs import configure_logging


def _settings() -> ConnectorSettings:
    return ConnectorSettings()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ocular_connector")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run")
    sub.add_parser("status")
    gen = sub.add_parser("generate-test-dicom")
    gen.add_argument("file", type=Path)
    gen.add_argument("--frames", type=int, default=1)
    gen.add_argument("--pixel-seed", type=int, default=0)
    gen.add_argument("--uids-from", type=Path, default=None)
    for name in ("echo", "send-dicom"):
        p = sub.add_parser(name)
        if name == "send-dicom":
            p.add_argument("files", type=Path, nargs="+")
            p.add_argument("--no-echo", action="store_true")
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=11112)
        p.add_argument("--called-aet", default="OCULAR_CONNECTOR")
        p.add_argument("--calling-aet", default="OCULAR_SENDER")
    args = parser.parse_args(argv)

    if args.command == "run":
        from ocular_connector.app import ConnectorApp

        settings = _settings()
        configure_logging(
            service=settings.service_name, environment=settings.environment.value,
            level=settings.log_level, fmt=settings.log_format,
        )  # fmt: skip
        ConnectorApp(settings).run_forever()
        return 0
    if args.command == "status":
        from ocular_connector.spooldb import SpoolDatabase

        settings = _settings()
        db = SpoolDatabase(settings.database_path)
        db.initialize()
        report = {
            **db.metrics(),
            "organization_id": db.get_meta("organization_id"),
            "connector_id": db.get_meta("connector_id"),
        }
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
        return 0
    if args.command == "generate-test-dicom":
        import pydicom

        from ocular_connector.devtools import generate_test_dicom

        uids: dict[str, str] = {}
        if args.uids_from:
            src = pydicom.dcmread(args.uids_from, stop_before_pixels=True)
            uids = {
                "study_uid": str(src.StudyInstanceUID),
                "series_uid": str(src.SeriesInstanceUID),
                "sop_uid": str(src.SOPInstanceUID),
            }
        generate_test_dicom(args.file, frames=args.frames, pixel_seed=args.pixel_seed, **uids)
        ds = pydicom.dcmread(args.file, stop_before_pixels=True)
        report = {"file": str(args.file), "synthetic": True,
                  "sop_instance_uid": str(ds.SOPInstanceUID)}  # fmt: skip
        sys.stdout.write(json.dumps(report) + "\n")
        return 0

    from ocular_connector.devtools import send_dicom

    files = args.files if args.command == "send-dicom" else []
    result = send_dicom(
        files, host=args.host, port=args.port, called_aet=args.called_aet,
        calling_aet=args.calling_aet, echo=args.command == "echo" or not args.no_echo,
    )  # fmt: skip
    report = {
        "associated": result.associated,
        "echo_status": None if result.echo_status is None else f"0x{result.echo_status:04X}",
        "store_statuses": [None if s is None else f"0x{s:04X}" for s in result.store_statuses],
    }
    sys.stdout.write(json.dumps(report) + "\n")
    ok = result.associated and (result.echo_status in (None, 0) or args.command == "send-dicom")
    ok = ok and all(s == 0 for s in result.store_statuses)
    if args.command == "echo":
        ok = result.associated and result.echo_status == 0
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
