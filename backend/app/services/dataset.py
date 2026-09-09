import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    AnalysisResult,
    AnalysisRun,
    DatasetAuditLog,
    DatasetDocument,
    DatasetSample,
    DocumentRegion,
    EvidenceSignal,
    ManipulationLabel,
)
from app.services.forensic.engine import FineGrainedAnalysisEngine
from app.services.forensic.persistence import persist_forensic_analysis_run
from app.services.metadata import analyze_metadata
from app.services.ocr.service import extract_fields
from app.services.risk import assess_risk
from app.services.tamper.service import analyze_document as analyze_tampering


def get_dataset_dashboard_stats(db: Session) -> dict[str, Any]:
    total_samples = db.scalar(select(func.count(DatasetSample.id))) or 0
    genuine_samples = db.scalar(select(func.count(DatasetSample.id)).where(DatasetSample.label == "Genuine")) or 0
    manipulated_samples = db.scalar(select(func.count(DatasetSample.id)).where(DatasetSample.label == "Manipulated")) or 0
    reference_samples = db.scalar(select(func.count(DatasetSample.id)).where(DatasetSample.label == "Reference")) or 0
    unknown_samples = db.scalar(select(func.count(DatasetSample.id)).where(DatasetSample.label == "Unknown")) or 0

    # Category counts
    cat_query = db.execute(
        select(ManipulationLabel.category, func.count(ManipulationLabel.id))
        .group_by(ManipulationLabel.category)
    ).all()
    categories = {cat: count for cat, count in cat_query}

    # Document type counts
    dt_query = db.execute(
        select(DatasetSample.document_type, func.count(DatasetSample.id))
        .group_by(DatasetSample.document_type)
    ).all()
    doc_types = {dt: count for dt, count in dt_query}

    # Recent uploads
    recent_query = (
        db.query(DatasetSample)
        .options(joinedload(DatasetSample.document), joinedload(DatasetSample.manipulation_labels))
        .order_by(DatasetSample.created_at.desc())
        .limit(5)
        .all()
    )

    recent_list = [
        {
            "id": str(sample.id),
            "file_name": sample.document.file_name if sample.document else "unknown",
            "document_type": sample.document_type,
            "label": sample.label,
            "severity": sample.severity,
            "created_at": sample.created_at.isoformat() if sample.created_at else None,
        }
        for sample in recent_query
    ]

    return {
        "total_samples": total_samples,
        "genuine_samples": genuine_samples,
        "manipulated_samples": manipulated_samples,
        "reference_samples": reference_samples,
        "unknown_samples": unknown_samples,
        "categories": categories,
        "document_types": doc_types,
        "recent_uploads": recent_list,
    }


def create_dataset_sample_record(
    db: Session,
    *,
    file_name: str,
    storage_path: str,
    file_size_bytes: int,
    mime_type: str,
    content_hash: str,
    content_bytes: bytes,
    document_type: str,
    label: str,
    severity: str,
    categories: list[str],
    regions_json: list[dict[str, Any]] | None,
    notes: str | None,
    uploaded_by: str,
    user_role: str = "ADMIN",
) -> DatasetSample:
    # Check duplicate hash
    existing_doc = db.scalar(select(DatasetDocument).where(DatasetDocument.content_hash == content_hash))
    if existing_doc and existing_doc.sample:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A dataset sample with identical SHA-256 hash ({content_hash[:16]}...) already exists (ID: {existing_doc.sample.id}).",
        )

    # 1. Create Document
    doc = DatasetDocument(
        file_name=file_name,
        storage_path=storage_path,
        file_size_bytes=file_size_bytes,
        mime_type=mime_type,
        content_hash=content_hash,
    )
    db.add(doc)
    db.flush()

    # 2. Create DatasetSample
    sample = DatasetSample(
        document_id=doc.id,
        document_type=document_type,
        label=label,
        severity=severity,
        notes=notes,
        uploaded_by=uploaded_by,
    )
    db.add(sample)
    db.flush()

    # 3. Create ManipulationLabels
    for cat in categories:
        if cat and cat.strip():
            db.add(ManipulationLabel(dataset_sample_id=sample.id, category=cat.strip()))

    # 4. Create DocumentRegions
    if regions_json:
        for r in regions_json:
            db.add(
                DocumentRegion(
                    dataset_sample_id=sample.id,
                    region_name=r.get("region_name", "Annotated Region"),
                    x=float(r.get("x", 0.0)),
                    y=float(r.get("y", 0.0)),
                    width=float(r.get("width", 0.0)),
                    height=float(r.get("height", 0.0)),
                    notes=r.get("notes"),
                )
            )

    # 5. Execute Multi-Signal Fine-Grained Analysis Pipeline & Store Run
    engine = FineGrainedAnalysisEngine()
    aggregated_res = engine.run_pipeline(
        data=content_bytes,
        document_type=document_type,
        content_type=mime_type,
    )
    run = persist_forensic_analysis_run(
        db=db,
        dataset_sample_id=sample.id,
        aggregated_result=aggregated_res,
        run_type="INGESTION_FINE_GRAINED_PIPELINE",
    )

    # 6. Store Audit Log
    db.add(
        DatasetAuditLog(
            action="DATASET_SAMPLE_UPLOADED",
            entity_type="dataset_sample",
            entity_id=str(sample.id),
            actor_username=uploaded_by,
            actor_role=user_role,
            details={"file_name": file_name, "label": label, "document_type": document_type, "severity": severity},
        )
    )

    db.commit()
    db.refresh(sample)
    return sample


def list_dataset_samples(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    document_type: str | None = None,
    label: str | None = None,
    category: str | None = None,
    severity: str | None = None,
) -> tuple[list[DatasetSample], int]:
    query = (
        db.query(DatasetSample)
        .options(
            joinedload(DatasetSample.document),
            joinedload(DatasetSample.manipulation_labels),
            joinedload(DatasetSample.regions),
        )
    )

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.join(DatasetSample.document).filter(
            (func.lower(DatasetDocument.file_name).like(term))
            | (func.lower(DatasetSample.notes).like(term))
            | (func.lower(DatasetDocument.content_hash).like(term))
        )

    if document_type and document_type.strip():
        query = query.filter(DatasetSample.document_type == document_type.strip())

    if label and label.strip():
        query = query.filter(DatasetSample.label == label.strip())

    if severity and severity.strip():
        query = query.filter(DatasetSample.severity == severity.strip())

    if category and category.strip():
        query = query.join(DatasetSample.manipulation_labels).filter(ManipulationLabel.category == category.strip())

    query = query.order_by(DatasetSample.created_at.desc())
    total = query.count()

    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()
    return items, total


def get_dataset_sample_detail(db: Session, sample_id: str) -> DatasetSample | None:
    try:
        sample_uuid = uuid.UUID(sample_id)
    except ValueError:
        return None

    return (
        db.query(DatasetSample)
        .options(
            joinedload(DatasetSample.document),
            joinedload(DatasetSample.manipulation_labels),
            joinedload(DatasetSample.regions),
            joinedload(DatasetSample.analysis_runs).joinedload(AnalysisRun.results),
            joinedload(DatasetSample.analysis_runs).joinedload(AnalysisRun.evidence_signals),
        )
        .filter(DatasetSample.id == sample_uuid)
        .first()
    )


def delete_dataset_sample_record(db: Session, sample_id: str, actor_username: str, actor_role: str = "ADMIN") -> None:
    sample = get_dataset_sample_detail(db, sample_id)
    if not sample:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset sample was not found.")

    doc = sample.document
    storage_path = doc.storage_path if doc else None

    # Record Audit Log before deletion
    db.add(
        DatasetAuditLog(
            action="DATASET_SAMPLE_DELETED",
            entity_type="dataset_sample",
            entity_id=str(sample.id),
            actor_username=actor_username,
            actor_role=actor_role,
            details={"file_name": doc.file_name if doc else None, "label": sample.label},
        )
    )

    db.delete(sample)
    if doc:
        db.delete(doc)
    db.commit()

    # Remove file from disk
    if storage_path and os.path.exists(storage_path):
        try:
            os.remove(storage_path)
        except OSError:
            pass
