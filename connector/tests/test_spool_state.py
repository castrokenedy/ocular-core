"""SQLite configuration/persistence, crash recovery (SQLite + filesystem), retention."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from ocular_connector.app import ConnectorApp
from ocular_connector.devtools import generate_test_dicom, send_dicom
from ocular_connector.durable import write_durable
from ocular_connector.recovery import recover
from ocular_connector.spooldb import SpoolDatabase, State, now_utc, ts
from ocular_connector.sync import purge_expired
from tests.conftest import SENDER, make_settings


def _store(app: ConnectorApp, path: Path) -> None:
    result = send_dicom([path], host="127.0.0.1", port=app.listener.port,
                        called_aet="OCULAR_CONNECTOR", calling_aet=SENDER)  # fmt: skip
    assert result.store_statuses == [0]


def test_sqlite_pragmas(data_dir: Path) -> None:
    db = SpoolDatabase(data_dir / "state" / "connector.sqlite3")
    db.initialize()
    pragmas = db.pragmas()
    assert str(pragmas["journal_mode"]).lower() == "wal"
    assert pragmas["synchronous"] == 2  # FULL
    assert pragmas["busy_timeout"] == 10000
    assert pragmas["foreign_keys"] == 1


def test_state_survives_restart_and_has_no_phi(
    start_app: Callable[..., ConnectorApp], dcm: Path, data_dir: Path
) -> None:
    app = start_app()
    _store(app, dcm)
    [before] = app.db.all_items()
    app.stop()

    restarted = start_app()
    [after] = restarted.db.all_items()
    assert after.id == before.id and after.sha256 == before.sha256
    assert after.state in (State.STORED, State.RETRY, State.UPLOADING)
    assert (data_dir / after.local_path).is_file()
    raw = (data_dir / "state" / "connector.sqlite3").read_bytes()
    for phi in (b"OCULAR^SYNTHETIC^TEST", b"SYNTHETIC-0001", b"19000101"):
        assert phi not in raw
    events = restarted.db.item_events(after.id)
    assert [e["to_state"] for e in events][:2] == ["RECEIVING", "STORED"]


def _seed(db: SpoolDatabase, data_dir: Path, dicom: Path, state: State, **extra: object) -> str:
    import uuid

    item_id = str(uuid.uuid4())
    rel = f"spool/{item_id}/original.dcm"
    data = dicom.read_bytes()
    if extra.pop("write", True):
        write_durable(data_dir / rel, data)
    with db.transaction() as conn:
        db.insert(conn, {
            "id": item_id, "local_path": rel, "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data), "sop_instance_uid": extra.pop("sop", item_id),
            "state": str(state), **extra,
        })  # fmt: skip
    return item_id


def test_recovery_reconciles_sqlite_and_filesystem(data_dir: Path, tmp_path: Path) -> None:
    settings = make_settings(data_dir)
    db = SpoolDatabase(settings.database_path)
    db.initialize()
    f = [generate_test_dicom(tmp_path / f"{n}.dcm") for n in range(6)]
    import pydicom

    sop = [str(pydicom.dcmread(x, stop_before_pixels=True).SOPInstanceUID) for x in f]
    uploading = _seed(db, data_dir, f[0], State.UPLOADING, sop=sop[0])
    receiving_done = _seed(db, data_dir, f[1], State.RECEIVING, sop=sop[1])
    receiving_lost = _seed(db, data_dir, f[2], State.RECEIVING, sop=sop[2], write=False)
    missing = _seed(db, data_dir, f[3], State.STORED, sop=sop[3], write=False)
    tampered = _seed(db, data_dir, f[4], State.RETRY, sop=sop[4])
    (data_dir / f"spool/{tampered}/original.dcm").write_bytes(b"corrupted")
    orphan_dir = data_dir / "spool" / "manual-copy"
    orphan_dir.mkdir(parents=True)
    (orphan_dir / "original.dcm").write_bytes(f[5].read_bytes())
    partial = data_dir / "spool" / "x" / "original.dcm.partial"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(b"half")

    report = recover(settings, db)

    states = {i.id: i for i in db.all_items()}
    assert states[uploading].state is State.STORED  # interrupted upload → back in the queue
    assert states[receiving_done].state is State.STORED  # write finished before the crash
    assert states[receiving_lost].state is State.ABORTED  # never acknowledged
    assert states[missing].state is State.QUARANTINED
    assert states[missing].quarantine_reason == "file_missing"
    assert states[tampered].state is State.QUARANTINED
    assert states[tampered].quarantine_reason == "checksum_mismatch"
    orphans = [i for i in states.values() if i.quarantine_reason == "orphan_file"]
    assert len(orphans) == 1 and (data_dir / orphans[0].local_path).is_file()  # moved, not deleted
    assert not partial.exists()
    assert report.requeued_uploads == 1 and report.completed_receiving == 1
    assert report.aborted_receiving == 1 and report.orphans_quarantined == 1
    assert report.partial_files_removed == 1
    # idempotent
    again = recover(settings, db)
    assert again.requeued_uploads == 0 and again.orphans_quarantined == 0


def test_retention_only_purges_expired_synced_items(data_dir: Path, tmp_path: Path) -> None:
    settings = make_settings(data_dir, connector_retention_days=1)
    db = SpoolDatabase(settings.database_path)
    db.initialize()
    old = now_utc() - timedelta(days=3)
    synced_old = _seed(db, data_dir, generate_test_dicom(tmp_path / "a.dcm"), State.SYNCED,
                       synced_at=ts(old))  # fmt: skip
    synced_new = _seed(db, data_dir, generate_test_dicom(tmp_path / "b.dcm"), State.SYNCED,
                       synced_at=ts(now_utc()))  # fmt: skip
    unsynced_old = _seed(db, data_dir, generate_test_dicom(tmp_path / "c.dcm"), State.RETRY,
                         stored_at=ts(old))  # fmt: skip
    quarantined = _seed(db, data_dir, generate_test_dicom(tmp_path / "d.dcm"), State.QUARANTINED)

    assert purge_expired(settings, db, now_utc() - timedelta(days=1)) == 1
    states = {i.id: i for i in db.all_items()}
    assert states[synced_old].state is State.PURGED and states[synced_old].purged_at
    assert not (data_dir / states[synced_old].local_path).exists()
    for kept in (synced_new, unsynced_old, quarantined):
        assert (data_dir / states[kept].local_path).is_file(), kept
    assert states[unsynced_old].state is State.RETRY


def test_default_retention_keeps_everything(data_dir: Path) -> None:
    settings = make_settings(data_dir)
    assert settings.connector_retention_days is None
