"""DIMSE: C-ECHO, C-STORE, association policy, durability before ACK, idempotency,
quarantine, disk safety, concurrency and byte preservation."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pydicom
import pytest

from ocular_connector import durable, receiver
from ocular_connector.app import ConnectorApp
from ocular_connector.devtools import generate_test_dicom, send_dicom, synthetic_dataset
from ocular_connector.spooldb import State
from tests.conftest import SENDER

CALLED = "OCULAR_CONNECTOR"


def send(app: ConnectorApp, *files: Path, calling: str = SENDER) -> list[int | None]:
    result = send_dicom(list(files), host="127.0.0.1", port=app.listener.port,
                        called_aet=CALLED, calling_aet=calling)  # fmt: skip
    assert result.associated
    return result.store_statuses


def dataset_bytes(part10: bytes) -> bytes:
    """Bytes after the File Meta Information (the part DIMSE actually carries)."""
    with BytesIO(part10) as fp:
        pydicom.filereader.read_preamble(fp, False)
        pydicom.filereader._read_file_meta_info(fp)
        return fp.read()


def test_c_echo_success(start_app: Callable[..., ConnectorApp]) -> None:
    app = start_app()
    result = send_dicom([], host="127.0.0.1", port=app.listener.port, called_aet=CALLED,
                        calling_aet=SENDER)  # fmt: skip
    assert result.associated and result.echo_status == 0x0000


def test_unauthorized_calling_ae_title_is_rejected(
    start_app: Callable[..., ConnectorApp], dcm: Path
) -> None:
    app = start_app()
    result = send_dicom([dcm], host="127.0.0.1", port=app.listener.port, called_aet=CALLED,
                        calling_aet="UNKNOWN_AE")  # fmt: skip
    assert result.associated is False
    wrong_called = send_dicom([], host="127.0.0.1", port=app.listener.port,
                              called_aet="SOMEONE_ELSE", calling_aet=SENDER)  # fmt: skip
    assert wrong_called.associated is False
    assert app.db.all_items() == []


def test_c_store_success_spools_durably(
    start_app: Callable[..., ConnectorApp], dcm: Path, data_dir: Path
) -> None:
    app = start_app()
    assert send(app, dcm) == [0x0000]
    [item] = app.db.all_items()
    assert item.state in (State.STORED, State.UPLOADING, State.RETRY)  # gateway is offline
    path = data_dir / item.local_path
    assert item.local_path == f"spool/{item.id}/original.dcm"  # internal UUID only
    spooled = path.read_bytes()
    assert hashlib.sha256(spooled).hexdigest() == item.sha256
    assert item.size_bytes == len(spooled)
    source = pydicom.dcmread(dcm, stop_before_pixels=True)
    assert item.sop_instance_uid == str(source.SOPInstanceUID)
    assert item.study_instance_uid == str(source.StudyInstanceUID)
    assert item.calling_ae_title == SENDER
    assert not list(path.parent.glob("*.partial"))


def test_received_dataset_bytes_are_preserved_and_file_meta_is_receiver_built(
    start_app: Callable[..., ConnectorApp], dcm: Path, data_dir: Path
) -> None:
    app = start_app()
    send(app, dcm)
    [item] = app.db.all_items()
    spooled = (data_dir / item.local_path).read_bytes()
    original = dcm.read_bytes()
    # The Data Set is byte-identical to what the sender had (same transfer syntax) ...
    assert dataset_bytes(spooled) == dataset_bytes(original)
    # ... but the Part 10 file is NOT: the file meta was rebuilt by the receiver.
    assert spooled != original
    meta = pydicom.dcmread(BytesIO(spooled), stop_before_pixels=True).file_meta
    sender_meta = pydicom.dcmread(dcm, stop_before_pixels=True).file_meta
    assert meta.ImplementationClassUID != sender_meta.ImplementationClassUID
    assert meta.MediaStorageSOPInstanceUID == sender_meta.MediaStorageSOPInstanceUID
    assert meta.TransferSyntaxUID == sender_meta.TransferSyntaxUID
    # clinical tags untouched
    a = pydicom.dcmread(BytesIO(spooled))
    b = pydicom.dcmread(dcm)
    for keyword in ("PatientName", "PatientID", "StudyInstanceUID", "SOPInstanceUID", "PixelData"):
        assert a.get(keyword) == b.get(keyword)


def test_success_is_only_returned_after_fsync_rename_and_commit(
    start_app: Callable[..., ConnectorApp], dcm: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = start_app()
    order: list[str] = []
    real_fsync, real_write = durable.os.fsync, durable.write_durable

    def spy_fsync(fd: int) -> None:
        order.append("fsync")
        real_fsync(fd)

    def spy_write(final: Path, data: bytes) -> None:
        real_write(final, data)
        order.append("renamed" if final.exists() else "missing")

    real_transition = app.db.transition

    def spy_transition(conn, item_id, to_state, **kw):  # type: ignore[no-untyped-def]
        ok = real_transition(conn, item_id, to_state, **kw)
        order.append(f"db:{to_state}")
        return ok

    monkeypatch.setattr(durable.os, "fsync", spy_fsync)
    monkeypatch.setattr(receiver, "write_durable", spy_write)
    monkeypatch.setattr(app.db, "transition", spy_transition)
    original_store = app.store.store

    def spy_store(*args, **kwargs):  # type: ignore[no-untyped-def]
        result = original_store(*args, **kwargs)
        order.append(f"ack:{result.status:#06x}")
        return result

    monkeypatch.setattr(app.store, "store", spy_store)
    assert send(app, dcm) == [0]
    ack = order.index("ack:0x0000")
    assert "fsync" in order[:ack]
    assert order.index("renamed") < order.index("db:STORED") < ack


def test_durable_write_failure_never_returns_success(
    start_app: Callable[..., ConnectorApp], dcm: Path, monkeypatch: pytest.MonkeyPatch,
    data_dir: Path,
) -> None:  # fmt: skip
    app = start_app()

    def broken_fsync(fd: int) -> None:
        raise OSError(5, "I/O error")

    monkeypatch.setattr(durable.os, "fsync", broken_fsync)
    [status] = send(app, dcm)
    assert status == receiver.PROCESSING_FAILURE
    [item] = app.db.all_items()
    assert item.state is State.ABORTED
    assert not (data_dir / item.local_path).exists()
    assert not list((data_dir / "spool").rglob("*.partial"))
    monkeypatch.undo()
    assert send(app, dcm) == [0]  # the modality retries → now stored
    assert {i.state for i in app.db.all_items()} >= {State.ABORTED}
    assert sum(i.state is not State.ABORTED for i in app.db.all_items()) == 1


def test_disk_below_threshold_refuses_with_out_of_resources(
    start_app: Callable[..., ConnectorApp], dcm: Path
) -> None:
    app = start_app(connector_min_free_disk_bytes=10**18)
    assert send(app, dcm) == [receiver.OUT_OF_RESOURCES]
    assert app.db.all_items() == []
    ready, body = app.ready()
    assert ready is False and body["checks"]["disk"] == "below_threshold"


def test_invalid_dicom_is_quarantined_and_not_acknowledged(
    start_app: Callable[..., ConnectorApp], tmp_path: Path, data_dir: Path
) -> None:
    app = start_app()
    ds = synthetic_dataset()
    del ds.StudyInstanceUID
    from ocular_connector.devtools import write_part10

    bad = write_part10(ds, tmp_path / "bad.dcm")
    assert send(app, bad) == [receiver.CANNOT_UNDERSTAND]
    [item] = app.db.all_items()
    assert item.state is State.QUARANTINED
    assert item.quarantine_reason == "invalid:STUDY_UID_MISSING"
    assert item.local_path.startswith("quarantine/")
    assert (data_dir / item.local_path).is_file()  # kept for humans, never deleted
    assert send(app, bad) == [receiver.CANNOT_UNDERSTAND]
    assert len(app.db.all_items()) == 1  # quarantine deduplicated by SHA-256


def test_same_sop_same_checksum_keeps_one_copy(
    start_app: Callable[..., ConnectorApp], dcm: Path, data_dir: Path
) -> None:
    app = start_app()
    assert send(app, dcm) == [0]
    assert send(app, dcm) == [0]
    assert send(app, dcm, dcm) == [0, 0]
    assert len(app.db.all_items()) == 1
    assert len(list((data_dir / "spool").glob("*/original.dcm"))) == 1


def test_same_sop_different_checksum_quarantines_and_keeps_the_first(
    start_app: Callable[..., ConnectorApp], dcm: Path, tmp_path: Path, data_dir: Path
) -> None:
    app = start_app()
    assert send(app, dcm) == [0]
    [first] = app.db.all_items()
    first_bytes = (data_dir / first.local_path).read_bytes()
    src = pydicom.dcmread(dcm, stop_before_pixels=True)
    changed = generate_test_dicom(
        tmp_path / "changed.dcm", study_uid=str(src.StudyInstanceUID),
        series_uid=str(src.SeriesInstanceUID), sop_uid=str(src.SOPInstanceUID), pixel_seed=9,
    )  # fmt: skip
    assert send(app, changed) == [0]  # durable in quarantine → acknowledged
    items = {i.id: i for i in app.db.all_items()}
    assert len(items) == 2
    conflict = next(i for i in items.values() if i.id != first.id)
    assert conflict.state is State.QUARANTINED
    assert conflict.quarantine_reason == "sop_checksum_conflict"
    assert (data_dir / first.local_path).read_bytes() == first_bytes  # never overwritten
    assert items[first.id].state is not State.QUARANTINED


def test_concurrent_c_stores(
    start_app: Callable[..., ConnectorApp], tmp_path: Path, data_dir: Path
) -> None:
    app = start_app()
    files = [generate_test_dicom(tmp_path / f"c{n}.dcm") for n in range(8)]
    same = files[0]
    statuses: list[int | None] = []
    lock = threading.Lock()

    def worker(path: Path) -> None:
        result = send(app, path)
        with lock:
            statuses.extend(result)

    threads = [threading.Thread(target=worker, args=(f,)) for f in [*files, same, same, same]]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert statuses == [0] * 11
    items = [i for i in app.db.all_items() if i.state is not State.ABORTED]
    assert len(items) == 8  # the 3 extra copies of `same` were local duplicates
    assert len(list((data_dir / "spool").glob("*/original.dcm"))) == 8
