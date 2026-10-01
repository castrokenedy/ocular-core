"""Local Lab backend smoke test: C-STORE → Connector → Gateway → Worker → Viewer API.

    python scripts/local_lab_smoke.py [--project ocular-gateway] [--frames 3] [--timeout 180]

Run from gateway/ with the Local Lab up (`docker compose up -d`). Uses only commands that
already exist in the containers:

  connector: python -m ocular_connector generate-test-dicom / send-dicom (synthetic, no PHI)
  gateway:   python -m app.cli show-study --verify-storage / create-dev-viewer-token (dev only)
             create-dev-patient + link-study-patient (explicit MANUAL association)
  postgres:  one read-only SELECT to find the instance by its synthetic SOP Instance UID

then calls the real Viewer API with a development user JWT (role `physician`) exactly as the
frontend does. Development only: create-dev-viewer-token refuses to run in production. The
token and the signed URLs are kept in memory and never printed; the report has no PHI.

Exit code: 0 all checks passed, 1 a check failed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

GATEWAY_DIR = Path(__file__).resolve().parents[1]
UID_RE = re.compile(r"^[0-9]+(\.[0-9]+)*$")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
TERMINAL = {"READY", "WARNING", "FAILED", "UNSUPPORTED"}
API = "/api/v1/imaging"
FIND_INSTANCE = """
SELECT id, study_id, organization_id, storage_status, coalesce(processing_status, 'STORED')
FROM imaging_instances WHERE sop_instance_uid = :'uid';
"""


class SmokeFailure(Exception):
    pass


class Smoke:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.gateway = args.gateway_url.rstrip("/")
        self.token: str | None = None
        self.report: dict[str, Any] = {"checks": []}

    # ------------------------------------------------------------- helpers
    def compose(self, *args: str, stdin: str | None = None) -> str:
        # Docker output is UTF-8 on every platform (see connector/tests/test_lab_docker.py).
        result = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["docker", "compose", "-p", self.args.project, *args],  # noqa: S607
            cwd=GATEWAY_DIR,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
        )
        if result.returncode != 0:
            step = " ".join(args[:4])
            raise SmokeFailure(f"`docker compose {step}` failed: {result.stderr[-800:]}")
        return result.stdout

    def connector(self, *args: str) -> Any:
        return json.loads(
            self.compose("exec", "-T", "connector", "python", "-m", "ocular_connector", *args)
        )

    def gateway_cli(self, *args: str) -> Any:
        return json.loads(self.compose("exec", "-T", "gateway", "python", "-m", "app.cli", *args))

    def find_instance(self, sop_uid: str) -> list[str]:
        out = self.compose(
            "exec", "-T", "postgres", "psql", "-U", self.args.postgres_user,
            "-d", self.args.postgres_db, "-tA", "-v", "ON_ERROR_STOP=1", "-v", f"uid={sop_uid}",
            stdin=FIND_INSTANCE,
        )  # fmt: skip
        return out.strip().split("|") if out.strip() else []

    def check(self, name: str, ok: bool, **detail: Any) -> None:
        self.report["checks"].append({"check": name, "ok": ok, **detail})
        print(f"[{'OK' if ok else 'FAIL'}] {name}", file=sys.stderr, flush=True)
        if not ok:
            raise SmokeFailure(f"{name}: {json.dumps(detail, default=str)}")

    def http(self, url: str, *, auth: bool = True) -> tuple[int, dict[str, str], bytes]:
        request = urllib.request.Request(url)  # noqa: S310 - http(s) URLs we build
        if auth and self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    def api(self, path: str) -> Any:
        status, _, body = self.http(self.gateway + API + path)
        self.check(f"GET {API}{UUID_RE.sub('{id}', path)}", status == 200, status=status)
        return json.loads(body)

    # --------------------------------------------------------------- steps
    def run(self) -> None:
        deadline = time.monotonic() + 30
        status, _, _ = self.http(self.gateway + "/health/ready", auth=False)
        while status != 200 and time.monotonic() < deadline:  # DB briefly slow under load
            time.sleep(2)
            status, _, _ = self.http(self.gateway + "/health/ready", auth=False)
        self.check("gateway /health/ready", status == 200, status=status)

        # Inside the connector container (tmpfs), never on the host.
        name = f"/tmp/ocular-smoke-{uuid.uuid4().hex}.dcm"  # noqa: S108
        frames, seed = str(self.args.frames), str(int(time.time()) % 100_000)
        generated = self.connector(
            "generate-test-dicom", name, "--frames", frames, "--pixel-seed", seed
        )
        sop_uid = str(generated["sop_instance_uid"])
        synthetic = generated.get("synthetic") is True and bool(UID_RE.match(sop_uid))
        self.check("synthetic DICOM generated (generate-test-dicom)", synthetic)
        try:
            sent = self.connector(
                "send-dicom", name, "--host", "127.0.0.1", "--port", "11112",
                "--called-aet", self.args.called_aet, "--calling-aet", self.args.calling_aet,
            )  # fmt: skip
        finally:
            self.compose("exec", "-T", "connector", "rm", "-f", name)
        stored = sent.get("store_statuses") == ["0x0000"]
        self.check("C-ECHO + C-STORE accepted (0x0000)", stored, response=sent)

        seen: list[str] = []
        row: list[str] = []
        deadline = time.monotonic() + self.args.timeout
        while time.monotonic() < deadline:
            row = self.find_instance(sop_uid)
            if row and (not seen or seen[-1] != row[4]):
                seen.append(row[4])
            if row and row[4] in TERMINAL:
                break
            time.sleep(0.5)
        self.check("connector synced, gateway instance created", bool(row), sop_uid=sop_uid)
        instance_id, study_id, org_id, storage_status, processing = row
        self.report.update(
            instance_id=instance_id,
            study_id=study_id,
            organization_id=org_id,
            processing_states_observed=seen,
        )
        self.check("original stored", storage_status == "stored", status=storage_status)
        ready = processing in {"READY", "WARNING"}
        self.check("processing terminal (READY/WARNING)", ready, processing_status=processing)

        minted = self.gateway_cli(
            "create-dev-viewer-token", "--org-id", org_id, "--role", "physician", "--hours", "0.25"
        )
        self.token = str(minted["token"])

        study = self.api(f"/studies/{study_id}")
        self.report["patient_id"] = study.get("patient_id")
        series = self.api(f"/studies/{study_id}/series")["items"]
        self.api(f"/series/{series[0]['id']}/instances")
        detail = self.api(f"/instances/{instance_id}")
        derivatives = self.api(f"/instances/{instance_id}/derivatives")["items"]
        self.report["classification"] = detail["classification"]
        linked = bool(detail["thumbnail_derivative_id"] and detail["preview_derivative_id"])
        self.check("thumbnail_derivative_id and preview_derivative_id set", linked)
        provenance = all(d["source_sha256"] == detail["sha256"] for d in derivatives)
        self.check("derivative provenance: source_sha256 = original sha256", provenance)

        for derivative in derivatives:
            self.check_access(derivative)

        self.check_manual_link(org_id, study_id, instance_id, derivatives)

        shown = self.gateway_cli("show-study", study_id, "--org-id", org_id, "--verify-storage")
        original = shown["series"][0]["instances"][0]
        intact = (
            original["storage"]["verification"] == {"object_exists": True, "sha256_matches": True}
            and original["sha256"] == detail["sha256"]
            and original["storage"]["key"].endswith("/original.dcm")
        )
        self.check("original.dcm intact (exists, sha256 unchanged)", intact)

    def check_manual_link(
        self, org_id: str, study_id: str, instance_id: str, derivatives: list[dict[str, Any]]
    ) -> None:
        """The synthetic exam stays UNMATCHED; a MANUAL, audited link makes it visible."""
        patient = self.gateway_cli("create-dev-patient", "--org-id", org_id)
        patient_id = str(patient["patient_id"])
        timeline = f"/patients/{patient_id}/timeline"
        before = [i["study_id"] for i in self.api(timeline)["items"]]
        self.check("timeline before link: study absent", study_id not in before)
        jobs = "SELECT count(*) FROM processing_jobs WHERE entity_id = :'id'::uuid;"
        jobs_before = self.sql_scalar(jobs, id=instance_id)

        link = self.gateway_cli(
            "link-study-patient", study_id, "--org-id", org_id, "--patient-id", patient_id,
            "--reason", "local-lab-smoke: manual link", "--actor", "local-lab-smoke",
        )  # fmt: skip
        manual = link.get("status") == "linked" and link.get("match_result") == "MANUAL"
        self.check("link-study-patient -> linked, match_result MANUAL", manual, response=link)
        after = [i["study_id"] for i in self.api(timeline)["items"]]
        self.check("timeline after link: study exactly once", after.count(study_id) == 1)

        again = self.api(f"/instances/{instance_id}/derivatives")["items"]
        unchanged = sorted(d["id"] for d in again) == sorted(d["id"] for d in derivatives)
        self.check("link did not touch derivatives", unchanged)
        self.check(
            "link did not create processing jobs",
            self.sql_scalar(jobs, id=instance_id) == jobs_before,
        )
        self.report["patient_association"] = {
            "mode": "MANUAL (link-study-patient)",
            "patient_id": patient_id,
            "previous_match_result": link.get("previous_match_result"),
        }

    def sql_scalar(self, query: str, **variables: str) -> str:
        """Read-only query on stdin; values are bound as psql variables (:'name')."""
        bound = [arg for name, value in variables.items() for arg in ("-v", f"{name}={value}")]
        return self.compose(
            "exec", "-T", "postgres", "psql", "-U", self.args.postgres_user,
            "-d", self.args.postgres_db, "-tA", "-v", "ON_ERROR_STOP=1", *bound,
            stdin=query,
        ).strip()  # fmt: skip

    def check_access(self, derivative: dict[str, Any]) -> None:
        kind = derivative["derivative_type"]
        access = self.api(f"/derivatives/{derivative['id']}/access")
        url = str(access["url"])
        status, headers, body = self.http(url, auth=False)
        valid = (
            status == 200
            and headers.get("Content-Type") == "image/webp"
            and body[:4] == b"RIFF"
            and body[8:12] == b"WEBP"
            and hashlib.sha256(body).hexdigest() == derivative["derivative_sha256"]
        )
        self.check(f"{kind}: signed GET -> 200 image/webp, WebP, sha256 matches", valid,
                   status=status, size=len(body))  # fmt: skip
        unsigned = urllib.parse.urlsplit(url)._replace(query="").geturl()
        status, _, _ = self.http(unsigned, auth=False)
        self.check(f"{kind}: same object unsigned -> 403 (private bucket)", status == 403,
                   status=status)  # fmt: skip
        self.report.setdefault("derivatives", []).append(
            {
                "type": kind,
                "width": derivative["width"],
                "height": derivative["height"],
                "sha256_prefix": derivative["derivative_sha256"][:16],
                "signed_url_host": urllib.parse.urlsplit(url).netloc,
                "expires_at": access["expires_at"],
            }
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local Lab backend smoke test (dev only).")
    parser.add_argument("--project", default="ocular-gateway", help="docker compose project")
    parser.add_argument("--gateway-url", default="http://127.0.0.1:8000")
    parser.add_argument("--frames", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--called-aet", default="OCULAR_CONNECTOR")
    parser.add_argument("--calling-aet", default="OCULAR_SENDER")
    parser.add_argument("--postgres-user", default="ocular")
    parser.add_argument("--postgres-db", default="ocular")
    smoke = Smoke(parser.parse_args(argv))
    try:
        smoke.run()
        smoke.report["result"] = "PASSED"
    except (SmokeFailure, KeyError, IndexError, ValueError) as exc:
        smoke.report["result"] = "FAILED"
        smoke.report["error"] = str(exc) if isinstance(exc, SmokeFailure) else repr(exc)
    print(json.dumps(smoke.report, indent=2, default=str))
    return 0 if smoke.report["result"] == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
