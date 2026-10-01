"""DIMSE listener (LAN only): Verification SCP (C-ECHO) + Storage SCP (C-STORE).

* Presentation contexts: pynetdicom's `StoragePresentationContexts` (the common
  storage SOP classes) plus the ophthalmic ones, each with ALL transfer syntaxes
  — compressed data is accepted and stored exactly as received (never decoded or
  transcoded).
* Association policy: the Called AE Title must be ours; the Calling AE Title must
  be in CONNECTOR_ALLOWED_CALLING_AETS (empty list = any, refused in production
  by configuration unless explicitly allowed). Rejections use A-ASSOCIATE-RJ
  "calling AE title not recognised".
* The C-STORE handler returns only what StoreService decides; Success only
  after durable local persistence.
"""

from __future__ import annotations

from typing import Any

from pynetdicom import AE, ALL_TRANSFER_SYNTAXES, StoragePresentationContexts, evt
from pynetdicom.sop_class import Verification  # type: ignore[attr-defined]

from ocular_connector.config import ConnectorSettings
from ocular_connector.logs import get_logger
from ocular_connector.receiver import StoreService

logger = get_logger(__name__)

# Ophthalmology storage SOP classes (ensured even if absent from the common list).
OPHTHALMIC_STORAGE = (
    "1.2.840.10008.5.1.4.1.1.77.1.5.1",  # Ophthalmic Photography 8 Bit Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.2",  # Ophthalmic Photography 16 Bit Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.4",  # Ophthalmic Tomography Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.5",  # Wide Field OP Stereographic Projection Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.6",  # Wide Field OP 3D Coordinates Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.7",  # Ophthalmic OCT En Face Image
    "1.2.840.10008.5.1.4.1.1.77.1.5.8",  # Ophthalmic OCT B-scan Volume Analysis
    "1.2.840.10008.5.1.4.1.1.78.7",  # Ophthalmic Axial Measurements
    "1.2.840.10008.5.1.4.1.1.78.8",  # Intraocular Lens Calculations
    "1.2.840.10008.5.1.4.1.1.80.1",  # Ophthalmic Visual Field Static Perimetry Measurements
    "1.2.840.10008.5.1.4.1.1.81.1",  # Ophthalmic Thickness Map
    "1.2.840.10008.5.1.4.1.1.82.1",  # Corneal Topography Map
    "1.2.840.10008.5.1.4.1.1.104.1",  # Encapsulated PDF
    "1.2.840.10008.5.1.4.1.1.7",  # Secondary Capture Image
    "1.2.840.10008.5.1.4.1.1.7.2",  # Multi-frame Grayscale Byte SC Image
    "1.2.840.10008.5.1.4.1.1.7.3",  # Multi-frame Grayscale Word SC Image
    "1.2.840.10008.5.1.4.1.1.7.4",  # Multi-frame True Color SC Image
)


def storage_sop_classes() -> list[str]:
    classes = [str(cx.abstract_syntax) for cx in StoragePresentationContexts]
    return classes + [uid for uid in OPHTHALMIC_STORAGE if uid not in classes]


def build_ae(settings: ConnectorSettings) -> Any:
    ae = AE(ae_title=settings.connector_ae_title)
    ae.maximum_pdu_size = settings.connector_max_pdu_bytes
    ae.maximum_associations = settings.connector_max_associations
    ae.dimse_timeout = settings.connector_dimse_timeout_seconds
    ae.network_timeout = settings.connector_network_timeout_seconds
    ae.acse_timeout = 30
    ae.require_called_aet = True
    ae.require_calling_aet = list(settings.connector_allowed_calling_aets)
    ae.add_supported_context(Verification)
    for sop_class in storage_sop_classes():
        ae.add_supported_context(sop_class, ALL_TRANSFER_SYNTAXES)
    return ae


class DicomListener:
    def __init__(self, settings: ConnectorSettings, store: StoreService) -> None:
        self.settings = settings
        self.store = store
        self._server: Any = None

    # ------------------------------------------------------------ handlers

    def _on_echo(self, event: Any) -> int:
        logger.info(
            "dicom.echo",
            extra={"event": "dicom.echo", "calling_ae_title": event.assoc.requestor.ae_title},
        )
        return 0x0000

    def _on_store(self, event: Any) -> int:
        try:
            part10: bytes = event.encoded_dataset(include_meta=True)
            result = self.store.store(
                part10,
                affected_sop_instance_uid=str(event.request.AffectedSOPInstanceUID),
                calling_ae_title=str(event.assoc.requestor.ae_title),
            )
        except Exception:  # never let an exception become an implicit ACK
            logger.exception("dicom.store.unexpected", extra={"event": "dicom.store.unexpected"})
            return 0x0110
        return result.status

    def _on_rejected(self, event: Any) -> None:
        logger.warning(
            "dicom.association.rejected",
            extra={
                "event": "dicom.association.rejected",
                "calling_ae_title": event.assoc.requestor.ae_title,
                "peer_address": event.assoc.requestor.address,
            },
        )

    def _on_accepted(self, event: Any) -> None:
        logger.info(
            "dicom.association.accepted",
            extra={
                "event": "dicom.association.accepted",
                "calling_ae_title": event.assoc.requestor.ae_title,
                "peer_address": event.assoc.requestor.address,
            },
        )

    # ------------------------------------------------------------ lifecycle

    def start(self) -> None:
        ae = build_ae(self.settings)
        handlers = [
            (evt.EVT_C_ECHO, self._on_echo),
            (evt.EVT_C_STORE, self._on_store),
            (evt.EVT_REJECTED, self._on_rejected),
            (evt.EVT_ACCEPTED, self._on_accepted),
        ]
        self._server = ae.start_server(
            (self.settings.connector_dicom_host, self.settings.connector_dicom_port),
            block=False,
            evt_handlers=handlers,
        )
        logger.info(
            "dicom.listener.started",
            extra={
                "event": "dicom.listener.started",
                "ae_title": self.settings.connector_ae_title,
                "port": self.port,
                "calling_aet_policy": "allowlist"
                if self.settings.connector_allowed_calling_aets
                else "any",
            },
        )

    @property
    def port(self) -> int:
        return int(self._server.server_address[1]) if self._server else 0

    @property
    def running(self) -> bool:
        return self._server is not None

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server = None
            logger.info("dicom.listener.stopped", extra={"event": "dicom.listener.stopped"})
