import re
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from io import BytesIO

from app.core.config import Settings
from app.utils.hash import sha256_digest


_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "application/pdf": (b"%PDF-",),
}
_EXTENSIONS = {"image/jpeg": {".jpg", ".jpeg"}, "image/png": {".png"}, "application/pdf": {".pdf"}}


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


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "unnamed-document"
    clean_name = filename.replace("\x00", "")
    safe_name = Path(clean_name).name
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", safe_name)
    return safe_name[:128] or "unnamed-document"


def generate_secure_storage_path(base_dir: Path, extension: str) -> Path:
    base_dir = base_dir.resolve()
    base_dir.mkdir(parents=True, exist_ok=True)

    clean_ext = "." + extension.lstrip(".").lower() if extension else ".bin"
    random_filename = f"{uuid4().hex}{clean_ext}"
    target_path = (base_dir / random_filename).resolve()

    if not target_path.is_relative_to(base_dir):
        raise HTTPException(status_code=400, detail="Path traversal attempt detected.")

    return target_path


async def validate_document_upload(
    upload: UploadFile, document_type: str, settings: Settings
) -> tuple[UUID, str, int, bytes]:
    filename = upload.filename or ""
    clean_filename = filename.replace("\x00", "")

    # Reject path traversal patterns in filename
    if ".." in clean_filename or "/" in clean_filename or "\\" in clean_filename:
        raise HTTPException(status_code=400, detail="Invalid filename or path traversal detected.")

    extension = ("." + clean_filename.rsplit(".", 1)[-1].lower()) if "." in clean_filename else ""

    if extension in _FORBIDDEN_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Executable and script file uploads are strictly forbidden.")

    if upload.content_type not in _SIGNATURES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported document format.",
        )

    if extension not in _EXTENSIONS[upload.content_type]:
        raise HTTPException(status_code=400, detail="The file extension does not match its content type.")

    data = await upload.read(settings.max_upload_size_bytes + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded document is empty.")
    if len(data) > settings.max_upload_size_bytes:
        raise HTTPException(status_code=413, detail="The uploaded document is too large.")

    # Check for executable magic bytes
    if any(data.startswith(sig) for sig in _EXECUTABLE_SIGNATURES):
        raise HTTPException(status_code=400, detail="Executable file headers detected. Upload rejected.")

    if not any(data.startswith(signature) for signature in _SIGNATURES[upload.content_type]):
        raise HTTPException(status_code=400, detail="The document content does not match its format.")

    if upload.content_type.startswith("image/"):
        try:
            with Image.open(BytesIO(data)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError):
            raise HTTPException(status_code=400, detail="The uploaded image is corrupted or unreadable.") from None

    return uuid4(), sha256_digest(data), len(data), data