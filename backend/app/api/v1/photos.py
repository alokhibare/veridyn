import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import PhotoCheckLog, PhotoDatabaseRecord
from app.db.session import get_db
from app.schemas.photos import (
    PhotoCheckHistoryItem,
    PhotoCheckHistoryResponse,
    PhotoCheckResponse,
    PhotoListResponse,
    PhotoRecordResponse,
    PhotoUploadBatchResponse,
)
from app.services.photo_db import (
    add_photo_bytes_to_db,
    check_photo_in_database,
    delete_photo_record,
    list_photo_records,
    read_and_validate_photo_upload,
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
                    detail=f"This exact photo is already in the database under '{existing.label}'.",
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
async def get_photo_image(photo_id: str, db: Session = Depends(get_db)):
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
async def remove_photo(photo_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    delete_photo_record(db, photo_id)
    return {"status": "deleted", "photo_id": photo_id}


@router.post("/check", response_model=PhotoCheckResponse)
async def check_single_photo(
    file: Annotated[UploadFile, File(...)],
    db: Session = Depends(get_db),
) -> PhotoCheckResponse:
    safe_name, _, size_bytes, _, content_hash, query_bgr, width, height = await read_and_validate_photo_upload(file)
    result = check_photo_in_database(
        db,
        file_name=safe_name,
        size_bytes=size_bytes,
        content_hash=content_hash,
        query_bgr=query_bgr,
        width=width,
        height=height,
    )
    matched = result["matched_photo"]
    return PhotoCheckResponse(
        check_id=result["check_id"],
        present_in_database=result["present_in_database"],
        verdict=result["verdict"],
        match_type=result["match_type"],
        confidence_score=result["confidence_score"],
        database_count=result["database_count"],
        message=result["message"],
        uploaded_file=result["uploaded_file"],
        matched_photo=_serialize_photo(matched) if matched else None,
        closest_candidate=result["closest_candidate"],
        signals=result["signals"],
        checked_at=result["checked_at"],
    )


@router.get("/checks/history", response_model=PhotoCheckHistoryResponse)
async def list_check_history(
    limit: Annotated[int, Query(ge=1, le=50)] = 15,
    db: Session = Depends(get_db),
) -> PhotoCheckHistoryResponse:
    items = (
        db.query(PhotoCheckLog)
        .order_by(PhotoCheckLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return PhotoCheckHistoryResponse(
        items=[
            PhotoCheckHistoryItem(
                id=item.id,
                uploaded_filename=item.uploaded_filename,
                uploaded_hash=item.uploaded_hash,
                present_in_database=item.present_in_database,
                match_type=item.match_type,
                confidence_score=item.confidence_score,
                matched_photo_id=item.matched_photo_id,
                matched_label=item.matched_label,
                created_at=item.created_at,
            )
            for item in items
        ],
        total=len(items),
    )
