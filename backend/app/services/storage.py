import hashlib
import os
import re
from pathlib import Path
from uuid import uuid4
from fastapi import HTTPException, status, UploadFile
from app.core.config import get_settings

STORAGE_DIR = Path("storage/dataset")
ALLOWED_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/tiff": ".tiff",
    "application/pdf": ".pdf",
}

_EXECUTABLE_SIGNATURES = (
    b"MZ",           # Windows PE Executable
    b"\x7fELF",      # Linux ELF Executable
    b"\xce\xfa\xed\xfe", # Mach-O 32-bit
    b"\xcf\xfa\xed\xfe", # Mach-O 64-bit
    b"<?php",        # PHP Script
    b"<%",           # ASP Script
    b"#!/",          # Shell Script
)

_FORBIDDEN_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".bat", ".cmd", ".sh", ".php",
    ".py", ".js", ".vbs", ".ps1", ".pl", ".cgi", ".jar", ".war", ".ear"
}


def ensure_storage_dir() -> Path:
    target = STORAGE_DIR.resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "document_sample.bin"
    clean_name = filename.replace("\x00", "")
    safe_name = Path(clean_name).name
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", safe_name)
    return safe_name[:128] or "document_sample.bin"


async def save_uploaded_dataset_file(file: UploadFile) -> tuple[str, str, int, bytes, str]:
    """
    Validates, hashes, and persists an uploaded dataset file safely.
    Returns: (sanitized_filename, relative_storage_path, file_size_bytes, content_bytes, sha256_hash)
    """
    settings = get_settings()
    filename = file.filename or ""
    clean_filename = filename.replace("\x00", "")

    if ".." in clean_filename or "/" in clean_filename or "\\" in clean_filename:
        raise HTTPException(status_code=400, detail="Invalid filename or path traversal detected.")

    extension = ("." + clean_filename.rsplit(".", 1)[-1].lower()) if "." in clean_filename else ""
    if extension in _FORBIDDEN_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Executable and script file uploads are strictly forbidden.")

    content = await file.read()
    size_bytes = len(content)

    if size_bytes > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum limit of {settings.max_upload_size_bytes // (1024 * 1024)} MB.",
        )

    if any(content.startswith(sig) for sig in _EXECUTABLE_SIGNATURES):
        raise HTTPException(status_code=400, detail="Executable file headers detected. Upload rejected.")

    mime_type = file.content_type or "application/octet-stream"
    if mime_type not in ALLOWED_MIME_TYPES and not clean_filename.lower().endswith((".png", ".jpg", ".jpeg", ".pdf", ".webp", ".tiff")):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File type is not supported. Please upload PNG, JPEG, WEBP, TIFF, or PDF files.",
        )

    content_hash = hashlib.sha256(content).hexdigest()
    clean_name = sanitize_filename(file.filename)
    target_dir = ensure_storage_dir()
    
    secure_filename = f"{uuid4().hex}_{clean_name}"
    target_path = (target_dir / secure_filename).resolve()

    if not target_path.is_relative_to(target_dir):
        raise HTTPException(status_code=400, detail="Path traversal attempt detected.")

    # Save to disk
    with open(target_path, "wb") as f:
        f.write(content)

    relative_path = str(target_path.as_posix())
    return clean_name, relative_path, size_bytes, content, content_hash

