import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import PhotoDatabaseRecord
from app.db.session import get_db
from app.schemas.photos import (
    HumanReviewRequest,
    HumanReviewResponse,
    PhotoCheckResponse,
    PhotoListResponse,
    PhotoRecordResponse,
    PhotoUploadBatchResponse,
)
from app.services.auth import UserRecord, require_admin
from app.services.photo_db import (
    add_photo_bytes_to_db,
    build_forensic_case_pdf,
    delete_photo_record,
    list_photo_records,
    read_and_validate_photo_upload,
    record_human_review,
    run_forensic_document_check,
)

router = APIRouter(prefix="/photos", tags=["photos"])


def _serialize_photo(record: PhotoDatabaseRecord) -> PhotoRecordResponse:
    prefix = get_settings().api_v1_prefix
    return PhotoRecordResponse(
        id=record.id,
        label=record.label,
        reference_code=record.reference_code,
        category=record.category,
        notes=record.notes,
        file_name=record.file_name,
        mime_type=record.mime_type,
        file_size_bytes=record.file_size_bytes,
        content_hash=record.content_hash,
        width=record.width,
        height=record.height,
        image_url=f"{prefix}/photos/{record.id}/image",
        created_at=record.created_at,
    )


@router.get("", response_model=PhotoListResponse)
async def list_photos(
    search: Annotated[str | None, Query(max_length=128)] = None,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> PhotoListResponse:
    records = list_photo_records(db, search=search)
    return PhotoListResponse(
        items=[_serialize_photo(r) for r in records],
        total=len(records),
    )


@router.post("", response_model=PhotoUploadBatchResponse, status_code=201)
async def add_photos_to_database(
    files: Annotated[list[UploadFile], File(...)],
    label: Annotated[str | None, Form()] = None,
    reference_code: Annotated[str | None, Form()] = None,
    category: Annotated[str, Form()] = "Identity Card",
    notes: Annotated[str | None, Form()] = None,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> PhotoUploadBatchResponse:
    if not files:
        raise HTTPException(status_code=400, detail="At least one photo file is required.")

    added: list[PhotoRecordResponse] = []
    skipped: list[dict[str, str]] = []
    multiple = len(files) > 1

    for idx, upload in enumerate(files):
        safe_name, mime, _, content, content_hash, _, _, _ = await read_and_validate_photo_upload(upload)
        existing = db.query(PhotoDatabaseRecord).filter(PhotoDatabaseRecord.content_hash == content_hash).first()
        if existing:
            if not multiple:
                raise HTTPException(
                    status_code=409,
                    detail=f"This exact photo is already stored under '{existing.label}'.",
                )
            skipped.append({"file_name": safe_name, "reason": f"Duplicate of '{existing.label}'"})
            continue

        item_label = label
        if multiple and label and label.strip():
            item_label = f"{label.strip()} ({idx + 1})"

        rec = add_photo_bytes_to_db(
            db,
            file_name=safe_name,
            mime_type=mime,
            content=content,
            label=item_label,
            reference_code=None if multiple else reference_code,
            category=category,
            notes=notes,
        )
        added.append(_serialize_photo(rec))

    return PhotoUploadBatchResponse(
        added=added,
        skipped=skipped,
        total_added=len(added),
    )


@router.get("/{photo_id}/image")
async def get_photo_image(
    photo_id: str,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
):
    from uuid import UUID

    try:
        uid = UUID(photo_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid photo ID.") from exc

    record = db.query(PhotoDatabaseRecord).filter(PhotoDatabaseRecord.id == uid).first()
    if not record:
        raise HTTPException(status_code=404, detail="Stored photo file not found.")

    if record.storage_path and os.path.exists(record.storage_path):
        return FileResponse(
            path=record.storage_path,
            media_type=record.mime_type or "image/jpeg",
            filename=record.file_name,
        )
    if record.image_data:
        return Response(
            content=record.image_data,
            media_type=record.mime_type or "image/jpeg",
        )
    raise HTTPException(status_code=404, detail="Stored photo file not found.")


@router.delete("/{photo_id}", status_code=200)
async def remove_photo(
    photo_id: str,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> dict[str, str]:
    delete_photo_record(db, photo_id)
    return {"status": "deleted", "photo_id": photo_id}


@router.post("/check", response_model=PhotoCheckResponse)
async def check_single_photo(
    file: Annotated[UploadFile, File(...)],
    document_type: Annotated[str, Form()] = "national_id",
    db: Session = Depends(get_db),
) -> PhotoCheckResponse:
    safe_name, mime_type, size_bytes, content, content_hash, query_bgr, width, height = await read_and_validate_photo_upload(file)
    result = run_forensic_document_check(
        db,
        file_name=safe_name,
        mime_type=mime_type,
        size_bytes=size_bytes,
        content=content,
        content_hash=content_hash,
        query_bgr=query_bgr,
        width=width,
        height=height,
        document_type=document_type,
    )
    return PhotoCheckResponse(**result)


@router.post("/cases/{case_id}/review", response_model=HumanReviewResponse)
async def submit_case_human_review(
    case_id: str,
    payload: HumanReviewRequest,
    db: Session = Depends(get_db),
) -> HumanReviewResponse:
    res = record_human_review(db, case_id=case_id, decision=payload.decision, notes=payload.notes)
    return HumanReviewResponse(**res)


@router.get("/cases/{case_id}/report")
async def download_forensic_pdf_report(
    case_id: str,
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes = build_forensic_case_pdf(db, case_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{case_id}-forensic-audit.pdf"'},
    )
