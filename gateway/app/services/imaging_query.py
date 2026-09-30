"""Read side of the Imaging Core: Study → Series → Instance → storage object.

Output is PHI-free by construction: patient_*_raw, accession number, study
date/time and free-text descriptions are never included (they stay in the
database for the clinical UI and human review).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_context import bind_db_context
from app.models import ImagingInstance, ImagingSeries, ImagingStudy
from app.repositories.imaging import ImagingRepository
from app.storage import ObjectStorageProvider, StorageError


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def study_summary(study: ImagingStudy) -> dict[str, Any]:
    return {
        "id": str(study.id),
        "organization_id": str(study.organization_id),
        "patient_id": str(study.patient_id) if study.patient_id else None,
        "exam_id": str(study.exam_id) if study.exam_id else None,
        "study_instance_uid": study.study_instance_uid,
        "modality": study.modality,
        "source": study.source,
        "status": study.status,
        "match_result": study.match_result,
        "received_at": _iso(study.received_at),
        "created_at": _iso(study.created_at),
        "updated_at": _iso(study.updated_at),
    }


def series_summary(series: ImagingSeries) -> dict[str, Any]:
    metadata = series.metadata_ or {}
    return {
        "id": str(series.id),
        "study_id": str(series.study_id),
        "series_instance_uid": series.series_instance_uid,
        "series_number": series.series_number,
        "modality": series.modality,
        "laterality": series.laterality,
        "body_part": series.body_part,
        "manufacturer": metadata.get("manufacturer"),
        "manufacturer_model_name": metadata.get("manufacturer_model_name"),
        "instance_count": series.instance_count,
        "created_at": _iso(series.created_at),
    }


def instance_summary(instance: ImagingInstance) -> dict[str, Any]:
    return {
        "id": str(instance.id),
        "series_id": str(instance.series_id),
        "sop_instance_uid": instance.sop_instance_uid,
        "sop_class_uid": instance.sop_class_uid,
        "instance_number": instance.instance_number,
        "transfer_syntax_uid": instance.transfer_syntax_uid,
        "rows": instance.rows,
        "columns": instance.columns,
        "number_of_frames": instance.number_of_frames,
        "photometric_interpretation": instance.photometric_interpretation,
        "bits_allocated": instance.bits_allocated,
        "bits_stored": instance.bits_stored,
        "sha256": instance.sha256,
        "size_bytes": instance.size_bytes,
        "storage": {
            "provider": instance.storage_provider,
            "bucket": instance.storage_bucket,
            "key": instance.storage_path,
            "status": instance.storage_status,
            "stored_at": _iso(instance.stored_at),
        },
        "created_at": _iso(instance.created_at),
    }


@dataclass
class StudyTree:
    study: ImagingStudy
    series: list[ImagingSeries]
    instances: list[ImagingInstance]
    # instance id → verification result (only when verify_storage=True)
    verification: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        by_series: dict[uuid.UUID, list[dict[str, Any]]] = {s.id: [] for s in self.series}
        for instance in self.instances:
            item = instance_summary(instance)
            if instance.id in self.verification:
                item["storage"]["verification"] = self.verification[instance.id]
            by_series.setdefault(instance.series_id, []).append(item)
        return {
            "study": {
                **study_summary(self.study),
                "series_count": len(self.series),
                "instance_count": len(self.instances),
            },
            "series": [{**series_summary(s), "instances": by_series[s.id]} for s in self.series],
        }


async def get_study_tree(
    session: AsyncSession,
    organization_id: uuid.UUID,
    study_id: uuid.UUID,
    *,
    storage: ObjectStorageProvider | None = None,
) -> StudyTree | None:
    """Tenant-scoped: another organization's study is indistinguishable from a missing one.
    With `storage`, each stored instance's object is re-hashed and compared with the DB."""
    await bind_db_context(session, organization_id=organization_id)
    repo = ImagingRepository(session)
    study = await repo.get_study(organization_id, study_id)
    if study is None:
        return None
    tree = StudyTree(
        study=study,
        series=await repo.list_series(organization_id, study_id),
        instances=await repo.list_instances(organization_id, study_id),
    )
    if storage is not None:
        for instance in tree.instances:
            tree.verification[instance.id] = await verify_instance_object(storage, instance)
    return tree


async def verify_instance_object(
    storage: ObjectStorageProvider, instance: ImagingInstance
) -> dict[str, Any]:
    try:
        actual = await storage.read_sha256(instance.storage_path)
    except StorageError as exc:
        return {"object_exists": None, "sha256_matches": None, "error": type(exc).__name__}
    return {
        "object_exists": actual is not None,
        "sha256_matches": actual is not None and actual == instance.sha256,
    }
