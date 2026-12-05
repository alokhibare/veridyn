from __future__ import annotations

import hashlib
import io
import os
import re
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import PhotoCheckLog, PhotoDatabaseRecord

PHOTO_STORAGE_DIR = Path(__file__).resolve().parents[2] / "storage" / "photo_db"
SEED_PHOTOS_DIR = Path(__file__).resolve().parents[1] / "seed_photos"

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
    "image/tiff": ".tiff",
}

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}

_EXECUTABLE_SIGNATURES = (
    b"MZ",
    b"\x7fELF",
    b"\xce\xfa\xed\xfe",
    b"\xcf\xfa\xed\xfe",
    b"<?php",
    b"<%",
    b"#!/",
)

SEED_METADATA: dict[str, dict[str, str]] = {
    "aditya_sharma_A7401B2C.jpg": {
        "label": "Aditya Sharma",
        "reference_code": "A7401B2C",
        "category": "Identity Card",
        "notes": "Reference identity card (DOB: 14/05/2001, Kanpur / Lucknow).",
    },
    "amina_okoro_K9382D4F.jpg": {
        "label": "Amina Okoro",
        "reference_code": "K9382D4F",
        "category": "Identity Card",
        "notes": "Reference identity card (DOB: 18/06/1996, Okhara City / Skyrefort).",
    },
}


def ensure_photo_storage_dir() -> Path:
    target = PHOTO_STORAGE_DIR.resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def sanitize_photo_filename(filename: str | None) -> str:
    if not filename:
        return "photo.jpg"
    clean_name = filename.replace("\x00", "")
    safe_name = Path(clean_name).name
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", safe_name)
    return safe_name[:128] or "photo.jpg"


def decode_image_bytes(data: bytes) -> tuple[np.ndarray, int, int]:
    """Decode raw bytes to BGR OpenCV array with EXIF orientation applied."""
    try:
        pil_img = Image.open(io.BytesIO(data))
        pil_img = ImageOps.exif_transpose(pil_img)
        rgb = pil_img.convert("RGB")
        width, height = rgb.size
        bgr = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
        return bgr, width, height
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not decode uploaded image file: {exc}",
        ) from exc


def compute_dhash_bits(bgr: np.ndarray, hash_size: int = 16) -> np.ndarray:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    return (resized[:, 1:] > resized[:, :-1]).flatten()


def dhash_bits_to_hex(bits: np.ndarray) -> str:
    packed = np.packbits(bits.astype(np.uint8))
    return packed.tobytes().hex()


def dhash_hex_similarity(hex_a: str | None, bits_b: np.ndarray) -> float:
    if not hex_a:
        return 0.0
    try:
        arr_a = np.unpackbits(np.frombuffer(bytes.fromhex(hex_a), dtype=np.uint8))
        if len(arr_a) != len(bits_b):
            return 0.0
        return float(1.0 - np.mean(arr_a != bits_b.astype(np.uint8)))
    except Exception:
        return 0.0


def _cap_gray(gray: np.ndarray, max_dim: int = 800) -> np.ndarray:
    h, w = gray.shape[:2]
    scale = min(1.0, float(max_dim) / float(max(h, w)))
    if scale < 1.0:
        return cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    return gray


def _is_valid_homography(H: np.ndarray | None, src_w: int, src_h: int) -> bool:
    if H is None or H.shape != (3, 3):
        return False
    if not np.isfinite(H).all():
        return False
    det_upper = float(np.linalg.det(H[:2, :2]))
    if not (0.04 <= abs(det_upper) <= 25.0):
        return False
    corners = np.float32([[0, 0], [src_w, 0], [src_w, src_h], [0, src_h]]).reshape(-1, 1, 2)
    warped_corners = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
    if not np.isfinite(warped_corners).all():
        return False
    return bool(cv2.isContourConvex(warped_corners.astype(np.float32)))


def compare_images_visual(query_bgr: np.ndarray, ref_bgr: np.ndarray, ref_dhash_hex: str | None = None) -> dict[str, Any]:
    """Compare query image against a stored reference image using ORB+RANSAC alignment, patch NCC, and dHash/Hist fallback."""
    query_bits = compute_dhash_bits(query_bgr)
    ref_bits = None
    if not ref_dhash_hex:
        ref_bits = compute_dhash_bits(ref_bgr)
        ref_dhash_hex = dhash_bits_to_hex(ref_bits)
    dhash_sim = dhash_hex_similarity(ref_dhash_hex, query_bits)

    # Color histogram correlation
    ha = cv2.calcHist([query_bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    hb = cv2.calcHist([ref_bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    cv2.normalize(ha, ha)
    cv2.normalize(hb, hb)
    hist_sim = float(max(0.0, cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL)))

    # Resized direct NCC
    ga_small = cv2.resize(cv2.cvtColor(query_bgr, cv2.COLOR_BGR2GRAY), (256, 160)).astype(np.float32)
    gb_small = cv2.resize(cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY), (256, 160)).astype(np.float32)
    va_s = (ga_small - ga_small.mean()).ravel()
    vb_s = (gb_small - gb_small.mean()).ravel()
    denom_s = float(np.linalg.norm(va_s) * np.linalg.norm(vb_s))
    resized_ncc = float(max(0.0, np.dot(va_s, vb_s) / denom_s)) if denom_s > 1e-6 else 0.0

    # ORB + RANSAC homography alignment
    ga = _cap_gray(cv2.cvtColor(query_bgr, cv2.COLOR_BGR2GRAY))
    gb = _cap_gray(cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2GRAY))
    orb = cv2.ORB_create(nfeatures=1000)
    kp1, des1 = orb.detectAndCompute(ga, None)
    kp2, des2 = orb.detectAndCompute(gb, None)

    inliers = 0
    inlier_rate = 0.0
    global_ncc = 0.0
    p25_patch_ncc = 0.0
    min_patch_ncc = 0.0
    homography_used = False

    if des1 is not None and des2 is not None and len(kp1) >= 10 and len(kp2) >= 10:
        bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        matches = bf.knnMatch(des1, des2, k=2)
        good = [m for pair in matches if len(pair) == 2 for m, n in [pair] if m.distance < 0.75 * n.distance]
        if len(good) >= 8:
            src_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
            dst_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
            H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
            inliers = int(mask.sum()) if mask is not None else 0
            if inliers >= 12 and _is_valid_homography(H, ga.shape[1], ga.shape[0]):
                warped = cv2.warpPerspective(ga, H, (gb.shape[1], gb.shape[0]))
                valid = warped > 0
                if int(valid.sum()) > 1000:
                    homography_used = True
                    inlier_rate = float(inliers / max(1, min(len(kp1), len(kp2))))
                    va = warped[valid].astype(np.float32)
                    vb = gb[valid].astype(np.float32)
                    va -= va.mean()
                    vb -= vb.mean()
                    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
                    global_ncc = float(max(0.0, np.dot(va, vb) / denom)) if denom > 1e-6 else 0.0

                    # 4x4 local patch NCC catches swapped faces/text on identical card templates
                    h_img, w_img = gb.shape
                    patch_nccs: list[float] = []
                    for r in range(4):
                        for c in range(4):
                            y0, y1 = r * h_img // 4, (r + 1) * h_img // 4
                            x0, x1 = c * w_img // 4, (c + 1) * w_img // 4
                            m = valid[y0:y1, x0:x1]
                            if float(m.mean()) < 0.5:
                                continue
                            pa = warped[y0:y1, x0:x1][m].astype(np.float32)
                            pb = gb[y0:y1, x0:x1][m].astype(np.float32)
                            pa -= pa.mean()
                            pb -= pb.mean()
                            pd = float(np.linalg.norm(pa) * np.linalg.norm(pb))
                            if pd > 1e-6:
                                patch_nccs.append(float(max(0.0, np.dot(pa, pb) / pd)))
                    if patch_nccs:
                        p25_patch_ncc = float(np.percentile(patch_nccs, 25))
                        min_patch_ncc = float(min(patch_nccs))

    if homography_used:
        visual_score = (
            0.35 * min(1.0, inlier_rate / 0.35)
            + 0.35 * global_ncc
            + 0.30 * p25_patch_ncc
        )
        is_match = (visual_score >= 0.80) and (min_patch_ncc >= 0.50) and (inliers >= 15)
        reason = (
            "Strong keypoint alignment and consistent regional pixel correlation."
            if is_match
            else "Template or partial layout similarity only; regional content (e.g., portrait/text) does not match."
            if global_ncc >= 0.65 and min_patch_ncc < 0.50
            else "Insufficient structural and regional visual similarity."
        )
    else:
        # Low-texture / plain portrait fallback
        visual_score = 0.40 * dhash_sim + 0.30 * hist_sim + 0.30 * resized_ncc
        is_match = (dhash_sim >= 0.88) and (hist_sim >= 0.90) and (resized_ncc >= 0.88)
        if not is_match:
            visual_score = min(visual_score, 0.78)
        reason = (
            "Direct perceptual hash, color histogram, and structural correlation match."
            if is_match
            else "No significant keypoint or perceptual visual match."
        )

    return {
        "is_match": bool(is_match),
        "confidence_score": round(float(visual_score) * 100.0, 2),
        "homography_used": homography_used,
        "inliers": inliers,
        "inlier_rate": round(inlier_rate * 100.0, 1),
        "global_ncc": round(global_ncc * 100.0, 1),
        "p25_patch_ncc": round(p25_patch_ncc * 100.0, 1),
        "min_patch_ncc": round(min_patch_ncc * 100.0, 1),
        "dhash_similarity": round(dhash_sim * 100.0, 1),
        "histogram_similarity": round(hist_sim * 100.0, 1),
        "resized_ncc": round(resized_ncc * 100.0, 1),
        "reason": reason,
    }


async def read_and_validate_photo_upload(file: UploadFile) -> tuple[str, str, int, bytes, str, np.ndarray, int, int]:
    settings = get_settings()
    filename = file.filename or "photo.jpg"
    clean_filename = filename.replace("\x00", "")

    if ".." in clean_filename or "/" in clean_filename or "\\" in clean_filename:
        raise HTTPException(status_code=400, detail="Invalid filename or path traversal detected.")

    ext = ("." + clean_filename.rsplit(".", 1)[-1].lower()) if "." in clean_filename else ""
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_IMAGE_MIME_TYPES and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Please upload an image file (JPG, JPEG, PNG, WEBP, BMP, or TIFF).",
        )

    content = await file.read()
    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if size_bytes > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum limit of {settings.max_upload_size_bytes // (1024 * 1024)} MB.",
        )
    if any(content.startswith(sig) for sig in _EXECUTABLE_SIGNATURES):
        raise HTTPException(status_code=400, detail="Executable file headers detected. Upload rejected.")

    bgr, width, height = decode_image_bytes(content)
    content_hash = hashlib.sha256(content).hexdigest()
    safe_name = sanitize_photo_filename(filename)
    resolved_mime = mime if mime in ALLOWED_IMAGE_MIME_TYPES else f"image/{ext.lstrip('.') or 'jpeg'}"
    return safe_name, resolved_mime, size_bytes, content, content_hash, bgr, width, height


def add_photo_bytes_to_db(
    db: Session,
    *,
    file_name: str,
    mime_type: str,
    content: bytes,
    label: str | None = None,
    reference_code: str | None = None,
    category: str = "Identity Card",
    notes: str | None = None,
    skip_if_duplicate: bool = False,
) -> PhotoDatabaseRecord:
    content_hash = hashlib.sha256(content).hexdigest()
    existing = db.scalar(select(PhotoDatabaseRecord).where(PhotoDatabaseRecord.content_hash == content_hash))
    if existing:
        if skip_if_duplicate:
            return existing
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This exact photo is already in the database under '{existing.label}' (ID: {existing.id}).",
        )

    bgr, width, height = decode_image_bytes(content)
    dhash_hex = dhash_bits_to_hex(compute_dhash_bits(bgr))
    safe_name = sanitize_photo_filename(file_name)

    target_dir = ensure_photo_storage_dir()
    secure_name = f"{uuid4().hex}_{safe_name}"
    target_path = (target_dir / secure_name).resolve()
    if not target_path.is_relative_to(target_dir):
        raise HTTPException(status_code=400, detail="Invalid storage target path.")

    with open(target_path, "wb") as f:
        f.write(content)

    derived_label = (label or "").strip()
    if not derived_label:
        derived_label = Path(safe_name).stem.replace("_", " ").replace("-", " ").strip() or "Unnamed Photo"

    record = PhotoDatabaseRecord(
        label=derived_label,
        reference_code=reference_code.strip() if reference_code and reference_code.strip() else None,
        category=(category or "Identity Card").strip(),
        notes=notes.strip() if notes and notes.strip() else None,
        file_name=safe_name,
        storage_path=str(target_path.as_posix()),
        mime_type=mime_type,
        file_size_bytes=len(content),
        content_hash=content_hash,
        dhash_hex=dhash_hex,
        width=width,
        height=height,
        image_data=content,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_photo_records(db: Session, search: str | None = None) -> list[PhotoDatabaseRecord]:
    query = db.query(PhotoDatabaseRecord)
    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            func.lower(PhotoDatabaseRecord.label).like(term)
            | func.lower(func.coalesce(PhotoDatabaseRecord.reference_code, "")).like(term)
            | func.lower(PhotoDatabaseRecord.file_name).like(term)
            | func.lower(PhotoDatabaseRecord.content_hash).like(term)
        )
    return query.order_by(PhotoDatabaseRecord.created_at.desc()).all()


def delete_photo_record(db: Session, photo_id: str) -> None:
    try:
        uid = UUID(photo_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid photo ID.") from exc
    record = db.query(PhotoDatabaseRecord).filter(PhotoDatabaseRecord.id == uid).first()
    if not record:
        raise HTTPException(status_code=404, detail="Photo record not found.")
    path = record.storage_path
    db.delete(record)
    db.commit()
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def check_photo_in_database(
    db: Session,
    *,
    file_name: str,
    size_bytes: int,
    content_hash: str,
    query_bgr: np.ndarray,
    width: int,
    height: int,
) -> dict[str, Any]:
    records = db.query(PhotoDatabaseRecord).order_by(PhotoDatabaseRecord.created_at.desc()).all()
    total_db = len(records)

    # 1. Exact SHA-256 check
    exact = next((r for r in records if r.content_hash == content_hash), None)
    if exact:
        signals = {
            "sha256_match": True,
            "visual_similarity": 100.0,
            "keypoint_inliers": None,
            "aligned_ncc": 100.0,
            "regional_consistency": 100.0,
            "dhash_similarity": 100.0,
            "reason": "Exact byte-for-byte SHA-256 hash match with stored database photo.",
        }
        log = PhotoCheckLog(
            uploaded_filename=file_name,
            uploaded_hash=content_hash,
            present_in_database=True,
            match_type="EXACT_HASH",
            confidence_score=100.0,
            matched_photo_id=exact.id,
            matched_label=exact.label,
            details_json=signals,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return {
            "check_id": str(log.id),
            "present_in_database": True,
            "verdict": "PRESENT",
            "match_type": "EXACT_HASH",
            "confidence_score": 100.0,
            "database_count": total_db,
            "message": f"Photo is PRESENT in database (Exact SHA-256 match with '{exact.label}').",
            "uploaded_file": {
                "file_name": file_name,
                "file_size_bytes": size_bytes,
                "content_hash": content_hash,
                "width": width,
                "height": height,
            },
            "matched_photo": exact,
            "closest_candidate": None,
            "signals": signals,
            "checked_at": log.created_at,
        }

    # 2. Visual comparison against every stored photo on disk
    best_match: tuple[PhotoDatabaseRecord, dict[str, Any]] | None = None
    best_candidate: tuple[PhotoDatabaseRecord, dict[str, Any]] | None = None

    for rec in records:
        ref_bytes: bytes | None = None
        if rec.storage_path and os.path.exists(rec.storage_path):
            try:
                with open(rec.storage_path, "rb") as f:
                    ref_bytes = f.read()
            except Exception:
                ref_bytes = None
        if ref_bytes is None and rec.image_data:
            ref_bytes = rec.image_data
        if not ref_bytes:
            continue
        try:
            ref_bgr, _, _ = decode_image_bytes(ref_bytes)
        except Exception:
            continue

        cmp_res = compare_images_visual(query_bgr, ref_bgr, rec.dhash_hex)
        if best_candidate is None or cmp_res["confidence_score"] > best_candidate[1]["confidence_score"]:
            best_candidate = (rec, cmp_res)
        if cmp_res["is_match"]:
            if best_match is None or cmp_res["confidence_score"] > best_match[1]["confidence_score"]:
                best_match = (rec, cmp_res)

    if best_match is not None:
        matched_rec, cmp_res = best_match
        signals = {
            "sha256_match": False,
            "visual_similarity": cmp_res["confidence_score"],
            "keypoint_inliers": cmp_res["inliers"],
            "aligned_ncc": cmp_res["global_ncc"],
            "regional_consistency": cmp_res["p25_patch_ncc"],
            "dhash_similarity": cmp_res["dhash_similarity"],
            "reason": cmp_res["reason"],
        }
        log = PhotoCheckLog(
            uploaded_filename=file_name,
            uploaded_hash=content_hash,
            present_in_database=True,
            match_type="VISUAL_MATCH",
            confidence_score=cmp_res["confidence_score"],
            matched_photo_id=matched_rec.id,
            matched_label=matched_rec.label,
            details_json=signals,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return {
            "check_id": str(log.id),
            "present_in_database": True,
            "verdict": "PRESENT",
            "match_type": "VISUAL_MATCH",
            "confidence_score": cmp_res["confidence_score"],
            "database_count": total_db,
            "message": f"Photo is PRESENT in database (Visual match {cmp_res['confidence_score']}% with '{matched_rec.label}').",
            "uploaded_file": {
                "file_name": file_name,
                "file_size_bytes": size_bytes,
                "content_hash": content_hash,
                "width": width,
                "height": height,
            },
            "matched_photo": matched_rec,
            "closest_candidate": None,
            "signals": signals,
            "checked_at": log.created_at,
        }

    # Not present in database
    closest_info = None
    if best_candidate is not None:
        cand_rec, cand_cmp = best_candidate
        signals = {
            "sha256_match": False,
            "visual_similarity": cand_cmp["confidence_score"],
            "keypoint_inliers": cand_cmp["inliers"],
            "aligned_ncc": cand_cmp["global_ncc"],
            "regional_consistency": cand_cmp["p25_patch_ncc"],
            "dhash_similarity": cand_cmp["dhash_similarity"],
            "reason": cand_cmp["reason"],
        }
        closest_info = {
            "id": str(cand_rec.id),
            "label": cand_rec.label,
            "reference_code": cand_rec.reference_code,
            "confidence_score": cand_cmp["confidence_score"],
            "reason": cand_cmp["reason"],
        }
        top_score = cand_cmp["confidence_score"]
    else:
        signals = {
            "sha256_match": False,
            "visual_similarity": 0.0,
            "keypoint_inliers": 0,
            "aligned_ncc": 0.0,
            "regional_consistency": 0.0,
            "dhash_similarity": 0.0,
            "reason": "Database currently contains no photos to compare against." if total_db == 0 else "No visual match found.",
        }
        top_score = 0.0

    log = PhotoCheckLog(
        uploaded_filename=file_name,
        uploaded_hash=content_hash,
        present_in_database=False,
        match_type="NOT_FOUND",
        confidence_score=top_score,
        matched_photo_id=None,
        matched_label=None,
        details_json=signals,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return {
        "check_id": str(log.id),
        "present_in_database": False,
        "verdict": "NOT_PRESENT",
        "match_type": "NOT_FOUND",
        "confidence_score": top_score,
        "database_count": total_db,
        "message": (
            "Photo database is empty. Add photos to the database first."
            if total_db == 0
            else f"Photo is NOT PRESENT in database (checked against {total_db} stored photo{'s' if total_db != 1 else ''})."
        ),
        "uploaded_file": {
            "file_name": file_name,
            "file_size_bytes": size_bytes,
            "content_hash": content_hash,
            "width": width,
            "height": height,
        },
        "matched_photo": None,
        "closest_candidate": closest_info,
        "signals": signals,
        "checked_at": log.created_at,
    }


def seed_default_photos(db: Session) -> int:
    """Seed initial reference photos into an empty database if seed_photos/ contains files."""
    count = db.scalar(select(func.count(PhotoDatabaseRecord.id))) or 0
    if count > 0 or not SEED_PHOTOS_DIR.exists():
        return 0

    added = 0
    for path in sorted(SEED_PHOTOS_DIR.iterdir()):
        if not path.is_file() or path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            continue
        meta = SEED_METADATA.get(path.name, {})
        ext = path.suffix.lower()
        mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else f"image/{ext.lstrip('.')}"
        content = path.read_bytes()
        add_photo_bytes_to_db(
            db,
            file_name=path.name,
            mime_type=mime,
            content=content,
            label=meta.get("label"),
            reference_code=meta.get("reference_code"),
            category=meta.get("category", "Identity Card"),
            notes=meta.get("notes"),
            skip_if_duplicate=True,
        )
        added += 1
    return added
