import hashlib
import io
from PIL import Image, ExifTags
from app.services.forensic.schemas import SignalResult


def analyze_file(data: bytes, content_type: str = "image/png") -> SignalResult:
    """MODULE 1 — File Analysis: MIME, extension, dimensions, size, SHA-256, EXIF, compression."""
    file_size = len(data)
    sha256_hash = hashlib.sha256(data).hexdigest()

    try:
        img = Image.open(io.BytesIO(data))
        width, height = img.size
        format_str = (img.format or "UNKNOWN").upper()

        # Metadata & EXIF Analysis
        exif_data = {}
        editing_signatures = []
        if hasattr(img, "_getexif") and img._getexif():
            raw_exif = img._getexif()
            for tag_id, val in raw_exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                exif_data[str(tag_name)] = str(val)[:100]

                # Check editing software signatures
                val_str = str(val).lower()
                for sig in ["photoshop", "gimp", "canva", "pixlr", "paint.net", "exiftool", "adobe"]:
                    if sig in val_str:
                        editing_signatures.append(f"{tag_name}: {val}")

        # Compression information
        info = img.info or {}
        dpi = info.get("dpi", (72, 72))

        score = 0.0
        findings = []
        if editing_signatures:
            score += 35.0
            findings.append(f"Editing software signature detected in EXIF: {', '.join(editing_signatures)}")

        if file_size < 15000:
            score += 15.0
            findings.append("Extremely small file size indicates heavy compression or low resolution source.")

        if width < 400 or height < 300:
            score += 20.0
            findings.append(f"Substandard document dimensions ({width}x{height}px).")

        status = "passed"
        if score >= 40:
            status = "failed"
        elif score >= 20:
            status = "warning"

        explanation = (
            f"File format: {format_str}, size: {file_size} bytes, dimensions: {width}x{height}px. "
            + ("; ".join(findings) if findings else "File structural metadata is consistent.")
        )

        return SignalResult(
            status=status,
            score=round(score, 2),
            explanation=explanation,
            method="EXIF & Header Binary Structure Analysis",
            supporting_region=None,
            details={
                "mime_type": content_type,
                "format": format_str,
                "file_size_bytes": file_size,
                "sha256": sha256_hash,
                "width": width,
                "height": height,
                "aspect_ratio": round(width / height, 4) if height else 0.0,
                "dpi": dpi,
                "exif": exif_data,
                "editing_signatures": editing_signatures,
            },
        )
    except Exception as exc:
        return SignalResult(
            status="failed",
            score=50.0,
            explanation=f"File binary structure analysis failed: {exc}",
            method="EXIF & Header Binary Structure Analysis",
            details={"mime_type": content_type, "file_size_bytes": file_size, "sha256": sha256_hash},
        )
