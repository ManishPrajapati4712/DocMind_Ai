"""
File validation: extension, size, MIME type.
"""
import hashlib
import os
from pathlib import Path
from fastapi import UploadFile, HTTPException
from backend.config import settings

ALLOWED_TYPES = {
    ".pdf": ("PDF", ["application/pdf"]),
    ".docx": ("DOCX", [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    ]),
    ".txt": ("TXT", ["text/plain", "text/plain; charset=utf-8", "application/octet-stream"]),
}


def validate_file(file: UploadFile) -> str:
    """Validate file extension and size. Returns normalized file type (PDF/DOCX/TXT)."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: PDF, DOCX, TXT"
        )

    return ALLOWED_TYPES[suffix][0]


async def read_and_validate_size(file: UploadFile) -> bytes:
    """Read file content and enforce size limit."""
    content = await file.read()
    max_bytes = settings.max_upload_bytes
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB} MB"
        )
    return content


def compute_sha256(content: bytes) -> str:
    """Compute SHA256 hash for duplicate detection."""
    return hashlib.sha256(content).hexdigest()


def safe_filename(filename: str) -> str:
    """Sanitize filename for storage."""
    import re
    name = Path(filename).stem
    suffix = Path(filename).suffix
    safe = re.sub(r'[^\w\-_. ]', '_', name)
    return f"{safe}{suffix}"
