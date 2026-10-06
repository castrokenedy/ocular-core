"""Viewer API read model. Every query is filtered by the caller's organization (and
RLS enforces it again in the database). Another tenant's resource is reported
exactly like a missing one (404 NOT_FOUND).

Pagination: opaque keyset cursors (base64url JSON of the last row's sort key) —
stable under inserts, no OFFSET scans.
"""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import Select, func, literal, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_context import bind_db_context
from app.domain.errors import InvalidRequest, NotFound
from app.imaging.vocabulary import (
    PIPELINE_NAME,
    PIPELINE_VERSION,
    RENDERER_VERSION,
    ClinicalModality,
    DerivativeType,
    Laterality,
    ProcessingStatus,
    aggregate_status,
    instance_processing_status,
    normalize_clinical_modality,
    normalize_laterality,
)
from app.models import ImagingDerivative, ImagingInstance, ImagingSeries, ImagingStudy
from app.repositories.patients import PatientRepository
from app.schemas.viewer import (
    DerivativeAccess,
    DerivativeList,
    DerivativeSummary,
    Device,
    InstanceDetail,
    InstancePage,
    InstanceSummary,
    PatientSummary,
    SeriesPage,
    SeriesSummary,
    StudyDetail,
    TimelineEntry,
    TimelinePage,
)
from app.storage import ObjectStorageProvider

_MIN_DATE = date(1, 1, 1)


def encode_cursor(values: dict[str, Any]) -> str:
    raw = json.dumps(values, separators=(",", ":"), default=str).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> dict[str, Any] | None:
    if not cursor:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.urlsafe_b64decode(padded.encode()))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        raise InvalidRequest("Invalid cursor.") from None
    if not isinstance(value, dict):
        raise InvalidRequest("Invalid cursor.")
    return value


def _numbered_key(after: dict[str, Any]) -> tuple[Any, Any]:
    try:
        return literal(int(after["n"])), literal(uuid.UUID(after["i"]))
    except (KeyError, TypeError, ValueError):
        raise InvalidRequest("Invalid cursor.") from None


def parse_id(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise NotFound() from None


@dataclass(frozen=True, slots=True)
class TimelineFilters:
    date_from: date | None = None
    date_to: date | None = None
    modality: ClinicalModality | None = None
    laterality: Laterality | None = None
    device: str | None = None
    status: ProcessingStatus | None = None


def _is_current(d: ImagingDerivative) -> bool:
    return (
        d.pipeline_name == PIPELINE_NAME
        and d.pipeline_version == PIPELINE_VERSION
        and d.renderer_version == RENDERER_VERSION
    )


def derivative_summary(d: ImagingDerivative) -> DerivativeSummary:
    return DerivativeSummary(
        id=str(d.id),
        derivative_type=DerivativeType(d.derivative_type),
        mime_type=d.mime_type,
        width=d.width,
        height=d.height,
        frame_index=d.frame_index,
        size_bytes=d.size_bytes,
        derivative_sha256=d.derivative_sha256,
        source_sha256=d.source_sha256,
        pipeline_name=d.pipeline_name,
        pipeline_version=d.pipeline_version,
        renderer_version=d.renderer_version,
        is_current=_is_current(d),
        created_at=d.created_at,
    )


class ViewerService:
    def __init__(self, session: AsyncSession, organization_id: uuid.UUID, *, page_max: int) -> None:
        self._session = session
        self.org = organization_id
        self.page_max = page_max

    def _limit(self, limit: int | None, default: int) -> int:
        value = limit or min(default, self.page_max)
        if value < 1 or value > self.page_max:
            raise InvalidRequest(f"limit must be between 1 and {self.page_max}.")
        return value

    async def _bind(self) -> None:
        await bind_db_context(self._session, organization_id=self.org)

    # ------------------------------------------------------------ shared aggregates

    async def _series_stats(self, series_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        """Per series: instance count, SOP classes, processing statuses."""
        stats: dict[uuid.UUID, dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "sop": set(), "statuses": []}
        )
        if not series_ids:
            return stats
        rows = await self._session.execute(
            select(
                ImagingInstance.series_id,
                ImagingInstance.sop_class_uid,
                ImagingInstance.storage_status,
                ImagingInstance.processing_status,
                func.count(),
            )
            .where(
                ImagingInstance.organization_id == self.org,
                ImagingInstance.series_id.in_(series_ids),
            )
            .group_by(
                ImagingInstance.series_id,
                ImagingInstance.sop_class_uid,
                ImagingInstance.storage_status,
                ImagingInstance.processing_status,
            )
        )
        for series_id, sop, storage, processing, n in rows:
            entry = stats[series_id]
            entry["count"] += int(n)
            if sop:
                entry["sop"].add(sop)
            entry["statuses"].extend([instance_processing_status(storage, processing)] * int(n))
        return stats

    async def _thumbnails(self, column: Any, ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
        """First current THUMBNAIL per `column` (series_id or instance_id)."""
        if not ids:
            return {}
        rows = await self._session.execute(
            select(column, ImagingDerivative.id)
            .where(
                ImagingDerivative.organization_id == self.org,
                column.in_(ids),
                ImagingDerivative.derivative_type == DerivativeType.THUMBNAIL.value,
                ImagingDerivative.status == "READY",
            )
            .order_by(
                column,
                ImagingDerivative.pipeline_version.desc(),
                ImagingDerivative.renderer_version.desc(),
                ImagingDerivative.created_at,
            )
            .distinct(column)
        )
        return {key: value for key, value in rows}

    @staticmethod
    def _series_modality(series: ImagingSeries, sop_classes: set[str]) -> ClinicalModality:
        found = {normalize_clinical_modality(series.modality, sop) for sop in sop_classes} or {
            normalize_clinical_modality(series.modality, None)
        }
        found.discard(ClinicalModality.UNKNOWN)
        return found.pop() if len(found) == 1 else ClinicalModality.UNKNOWN

    @staticmethod
    def _device(series: ImagingSeries) -> Device:
        meta = series.metadata_ or {}
        return Device(
            manufacturer=meta.get("manufacturer"), model=meta.get("manufacturer_model_name")
        )

    # ------------------------------------------------------------ timeline

    async def timeline(
        self, patient_id: str, filters: TimelineFilters, cursor: str | None, limit: int | None
    ) -> TimelinePage:
        await self._bind()
        page_size = self._limit(limit, 50)
        patient = parse_id(patient_id)
        sort_date = func.coalesce(ImagingStudy.study_date, _MIN_DATE)
        stmt: Select[Any] = select(ImagingStudy).where(
            ImagingStudy.organization_id == self.org, ImagingStudy.patient_id == patient
        )
        if filters.date_from:
            stmt = stmt.where(ImagingStudy.study_date >= filters.date_from)
        if filters.date_to:
            stmt = stmt.where(ImagingStudy.study_date <= filters.date_to)
        after = decode_cursor(cursor)
        if after:
            try:
                key = (
                    date.fromisoformat(after["d"]),
                    datetime.fromisoformat(after["c"]),
                    uuid.UUID(after["i"]),
                )
            except (KeyError, ValueError):
                raise InvalidRequest("Invalid cursor.") from None
            stmt = stmt.where(
                tuple_(sort_date, ImagingStudy.created_at, ImagingStudy.id)
                < tuple_(*(literal(v) for v in key))
            )
        stmt = stmt.order_by(
            sort_date.desc(), ImagingStudy.created_at.desc(), ImagingStudy.id.desc()
        ).limit(page_size + 1)
        studies = list((await self._session.scalars(stmt)).all())
        more = len(studies) > page_size
        studies = studies[:page_size]

        series = (
            list(
                (
                    await self._session.scalars(
                        select(ImagingSeries)
                        .where(
                            ImagingSeries.organization_id == self.org,
                            ImagingSeries.study_id.in_([s.id for s in studies]),
                        )
                        .order_by(ImagingSeries.series_number.nulls_last(), ImagingSeries.id)
                    )
                ).all()
            )
            if studies
            else []
        )
        stats = await self._series_stats([s.id for s in series])
        thumbs = await self._thumbnails(ImagingDerivative.series_id, [s.id for s in series])
        by_study: dict[uuid.UUID, list[ImagingSeries]] = defaultdict(list)
        for s in series:
            by_study[s.study_id].append(s)

        items: list[TimelineEntry] = []
        for study in studies:
            groups: dict[ClinicalModality, list[ImagingSeries]] = defaultdict(list)
            for s in by_study[study.id]:
                groups[self._series_modality(s, stats[s.id]["sop"])].append(s)
            for modality, members in groups.items():
                lateralities = sorted({normalize_laterality(s.laterality) for s in members})
                devices = [
                    d
                    for d in {
                        self._device(s).model_dump_json(): self._device(s) for s in members
                    }.values()
                ]
                statuses = [st for s in members for st in stats[s.id]["statuses"]]
                thumb = next((thumbs[s.id] for s in members if s.id in thumbs), None)
                entry = TimelineEntry(
                    study_id=str(study.id),
                    study_instance_uid=study.study_instance_uid,
                    study_date=study.study_date,
                    study_time=study.study_time,
                    study_description=study.study_description,
                    clinical_modality=modality,
                    dicom_modalities=sorted({s.modality for s in members if s.modality}),
                    laterality=lateralities[0] if len(lateralities) == 1 else Laterality.UNKNOWN,
                    lateralities=lateralities,
                    devices=devices,
                    processing_status=aggregate_status(statuses),
                    series_ids=[str(s.id) for s in members],
                    series_count=len(members),
                    instance_count=sum(stats[s.id]["count"] for s in members),
                    thumbnail_derivative_id=str(thumb) if thumb else None,
                    has_thumbnail=thumb is not None,
                )
                if self._matches(entry, filters):
                    items.append(entry)
        next_cursor = None
        if more and studies:
            last = studies[-1]
            next_cursor = encode_cursor(
                {
                    "d": (last.study_date or _MIN_DATE).isoformat(),
                    "c": last.created_at.isoformat(),
                    "i": str(last.id),
                }
            )
        return TimelinePage(
            patient_id=str(patient), items=items, next_cursor=next_cursor, limit=page_size
        )

    @staticmethod
    def _matches(entry: TimelineEntry, f: TimelineFilters) -> bool:
        if f.modality and entry.clinical_modality != f.modality:
            return False
        if f.laterality and f.laterality not in entry.lateralities:
            return False
        if f.status and entry.processing_status != f.status:
            return False
        if f.device:
            needle = f.device.lower()
            return any(
                needle in (d.manufacturer or "").lower() or needle in (d.model or "").lower()
                for d in entry.devices
            )
        return True

    # ------------------------------------------------------------ study / series / instances

    async def _study(self, study_id: str) -> ImagingStudy:
        await self._bind()
        study = (
            await self._session.scalars(
                select(ImagingStudy).where(
                    ImagingStudy.id == parse_id(study_id), ImagingStudy.organization_id == self.org
                )
            )
        ).one_or_none()
        if study is None:
            raise NotFound()
        return study

    async def patient_summary(self, patient_id: str) -> PatientSummary:
        """Unknown, malformed or other-organization ids are all the same 404."""
        await self._bind()
        record = await PatientRepository(self._session).get_summary(self.org, parse_id(patient_id))
        if record is None:
            raise NotFound()
        return PatientSummary(
            id=str(record.id),
            name=record.name,
            medical_record_number=record.medical_record_number,
            dob=record.dob,
            sex=record.sex,
        )

    async def get_study(self, study_id: str) -> StudyDetail:
        study = await self._study(study_id)
        series = list(
            (
                await self._session.scalars(
                    select(ImagingSeries).where(
                        ImagingSeries.organization_id == self.org,
                        ImagingSeries.study_id == study.id,
                    )
                )
            ).all()
        )
        stats = await self._series_stats([s.id for s in series])
        modalities = sorted({self._series_modality(s, stats[s.id]["sop"]) for s in series})
        return StudyDetail(
            id=str(study.id),
            patient_id=str(study.patient_id) if study.patient_id else None,
            exam_id=str(study.exam_id) if study.exam_id else None,
            study_instance_uid=study.study_instance_uid,
            study_date=study.study_date,
            study_time=study.study_time,
            study_description=study.study_description,
            dicom_modality=study.modality,
            clinical_modalities=modalities,
            status=study.status,
            match_result=study.match_result,
            processing_status=aggregate_status(
                st for s in series for st in stats[s.id]["statuses"]
            ),
            series_count=len(series),
            instance_count=sum(stats[s.id]["count"] for s in series),
            received_at=study.received_at,
            updated_at=study.updated_at,
        )

    async def list_series(self, study_id: str, cursor: str | None, limit: int | None) -> SeriesPage:
        study = await self._study(study_id)
        page_size = self._limit(limit, 100)
        number = func.coalesce(ImagingSeries.series_number, 2**31 - 1)
        stmt = select(ImagingSeries).where(
            ImagingSeries.organization_id == self.org, ImagingSeries.study_id == study.id
        )
        after = decode_cursor(cursor)
        if after:
            stmt = stmt.where(tuple_(number, ImagingSeries.id) > tuple_(*_numbered_key(after)))
        rows = list(
            (
                await self._session.scalars(
                    stmt.order_by(number, ImagingSeries.id).limit(page_size + 1)
                )
            ).all()
        )
        more, rows = len(rows) > page_size, rows[:page_size]
        stats = await self._series_stats([s.id for s in rows])
        thumbs = await self._thumbnails(ImagingDerivative.series_id, [s.id for s in rows])
        items = [
            SeriesSummary(
                id=str(s.id),
                study_id=str(s.study_id),
                series_instance_uid=s.series_instance_uid,
                series_number=s.series_number,
                series_description=s.series_description,
                dicom_modality=s.modality,
                clinical_modality=self._series_modality(s, stats[s.id]["sop"]),
                laterality=normalize_laterality(s.laterality),
                device=self._device(s),
                instance_count=stats[s.id]["count"],
                processing_status=aggregate_status(stats[s.id]["statuses"]),
                thumbnail_derivative_id=str(thumbs[s.id]) if s.id in thumbs else None,
            )
            for s in rows
        ]
        last = rows[-1] if rows else None
        next_cursor = (
            encode_cursor(
                {
                    "n": last.series_number if last.series_number is not None else 2**31 - 1,
                    "i": str(last.id),
                }
            )
            if more and last
            else None
        )
        return SeriesPage(items=items, next_cursor=next_cursor, limit=page_size)

    async def _current_derivatives(
        self, instance_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, dict[str, uuid.UUID]]:
        if not instance_ids:
            return {}
        rows = await self._session.scalars(
            select(ImagingDerivative)
            .where(
                ImagingDerivative.organization_id == self.org,
                ImagingDerivative.instance_id.in_(instance_ids),
                ImagingDerivative.status == "READY",
            )
            .order_by(
                ImagingDerivative.pipeline_version,
                ImagingDerivative.renderer_version,
                ImagingDerivative.created_at,
            )
        )
        out: dict[uuid.UUID, dict[str, uuid.UUID]] = defaultdict(dict)
        for d in rows:  # later (newer version) rows win
            out[d.instance_id][d.derivative_type] = d.id
        return out

    def _instance_summary(
        self, i: ImagingInstance, series: ImagingSeries | None, derivs: dict[str, uuid.UUID]
    ) -> dict[str, Any]:
        meta = (i.processing_metadata or {}).get("imaging") or {}
        thumb, preview = derivs.get("THUMBNAIL"), derivs.get("PREVIEW")
        return {
            "id": str(i.id),
            "series_id": str(i.series_id),
            "study_id": str(i.study_id),
            "sop_instance_uid": i.sop_instance_uid,
            "sop_class_uid": i.sop_class_uid,
            "instance_number": i.instance_number,
            "rows": i.rows,
            "columns": i.columns,
            "number_of_frames": i.number_of_frames,
            "laterality": normalize_laterality(
                meta.get("image_laterality"),
                meta.get("laterality"),
                series.laterality if series else None,
            ),
            "processing_status": instance_processing_status(i.storage_status, i.processing_status),
            "classification": i.processing_classification,
            "processing_error_code": i.processing_error_code,
            "thumbnail_derivative_id": str(thumb) if thumb else None,
            "preview_derivative_id": str(preview) if preview else None,
        }

    async def list_instances(
        self, series_id: str, cursor: str | None, limit: int | None
    ) -> InstancePage:
        await self._bind()
        series = (
            await self._session.scalars(
                select(ImagingSeries).where(
                    ImagingSeries.id == parse_id(series_id),
                    ImagingSeries.organization_id == self.org,
                )
            )
        ).one_or_none()
        if series is None:
            raise NotFound()
        page_size = self._limit(limit, 100)
        number = func.coalesce(ImagingInstance.instance_number, 2**31 - 1)
        stmt = select(ImagingInstance).where(
            ImagingInstance.organization_id == self.org, ImagingInstance.series_id == series.id
        )
        after = decode_cursor(cursor)
        if after:
            stmt = stmt.where(tuple_(number, ImagingInstance.id) > tuple_(*_numbered_key(after)))
        rows = list(
            (
                await self._session.scalars(
                    stmt.order_by(number, ImagingInstance.id).limit(page_size + 1)
                )
            ).all()
        )
        more, rows = len(rows) > page_size, rows[:page_size]
        derivs = await self._current_derivatives([i.id for i in rows])
        items = [
            InstanceSummary(**self._instance_summary(i, series, derivs.get(i.id, {}))) for i in rows
        ]
        last = rows[-1] if rows else None
        next_cursor = (
            encode_cursor(
                {
                    "n": last.instance_number if last.instance_number is not None else 2**31 - 1,
                    "i": str(last.id),
                }
            )
            if more and last
            else None
        )
        return InstancePage(items=items, next_cursor=next_cursor, limit=page_size)

    async def _instance(self, instance_id: str) -> ImagingInstance:
        await self._bind()
        instance = (
            await self._session.scalars(
                select(ImagingInstance).where(
                    ImagingInstance.id == parse_id(instance_id),
                    ImagingInstance.organization_id == self.org,
                )
            )
        ).one_or_none()
        if instance is None:
            raise NotFound()
        return instance

    async def _derivatives(self, instance: ImagingInstance) -> list[ImagingDerivative]:
        return list(
            (
                await self._session.scalars(
                    select(ImagingDerivative)
                    .where(
                        ImagingDerivative.organization_id == self.org,
                        ImagingDerivative.instance_id == instance.id,
                    )
                    .order_by(
                        ImagingDerivative.pipeline_version.desc(),
                        ImagingDerivative.renderer_version.desc(),
                        ImagingDerivative.derivative_type,
                        ImagingDerivative.created_at,
                    )
                )
            ).all()
        )

    async def get_instance(self, instance_id: str) -> InstanceDetail:
        instance = await self._instance(instance_id)
        series = await self._session.get(ImagingSeries, instance.series_id)
        derivatives = await self._derivatives(instance)
        current = {d.derivative_type: d.id for d in reversed(derivatives) if d.status == "READY"}
        metadata = instance.processing_metadata or {}
        return InstanceDetail(
            **self._instance_summary(instance, series, current),
            transfer_syntax_uid=instance.transfer_syntax_uid,
            photometric_interpretation=instance.photometric_interpretation,
            bits_allocated=instance.bits_allocated,
            bits_stored=instance.bits_stored,
            sha256=instance.sha256,
            size_bytes=instance.size_bytes,
            stored_at=instance.stored_at,
            processed_at=instance.processed_at,
            processing_pipeline_version=instance.processing_pipeline_version,
            frame_manifest=metadata.get("frame_manifest"),
            processing_warnings=list(metadata.get("warnings") or []),
            imaging_metadata=metadata.get("imaging"),
            derivatives=[derivative_summary(d) for d in derivatives],
        )

    async def list_derivatives(self, instance_id: str) -> DerivativeList:
        instance = await self._instance(instance_id)
        return DerivativeList(
            instance_id=str(instance.id),
            items=[derivative_summary(d) for d in await self._derivatives(instance)],
        )

    async def derivative_access(
        self, derivative_id: str, storage: ObjectStorageProvider, ttl_seconds: int
    ) -> DerivativeAccess:
        await self._bind()
        derivative = (
            await self._session.scalars(
                select(ImagingDerivative).where(
                    ImagingDerivative.id == parse_id(derivative_id),
                    ImagingDerivative.organization_id == self.org,
                    ImagingDerivative.status == "READY",
                )
            )
        ).one_or_none()
        if derivative is None:
            raise NotFound()
        target = await storage.create_download_target(
            derivative.storage_key, expires_in_seconds=ttl_seconds
        )
        return DerivativeAccess(
            derivative_id=str(derivative.id),
            derivative_type=DerivativeType(derivative.derivative_type),
            url=target.url,
            method=target.method,
            expires_at=min(target.expires_at, datetime.now(UTC) + timedelta(seconds=ttl_seconds)),
            mime_type=derivative.mime_type,
            width=derivative.width,
            height=derivative.height,
            frame_index=derivative.frame_index,
            derivative_sha256=derivative.derivative_sha256,
        )


__all__ = ["TimelineFilters", "ViewerService"]
