"""
Document routes: upload, list, rename, delete, download, preview.
"""
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.models import get_db, Document, User
from backend.auth.dependencies import get_current_user
from backend.services.document_service import (
    save_document_file, index_document_background, get_user_documents
)
from backend.services.analytics_service import log_event
from backend.utils.file_validation import validate_file, read_and_validate_size, compute_sha256, safe_filename
from backend.config import settings

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload")
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = []
    for file in files:
        try:
            # Validate
            file_type = validate_file(file)
            content = await read_and_validate_size(file)
            file_hash = compute_sha256(content)

            # Duplicate check
            dup = await db.execute(
                select(Document).where(
                    Document.user_id == current_user.id,
                    Document.file_hash == file_hash,
                )
            )
            if dup.scalar_one_or_none():
                results.append({"name": file.filename, "status": "duplicate", "message": "File already exists"})
                continue

            # Save file
            safe_name = f"{uuid.uuid4()}_{safe_filename(file.filename)}"
            storage_path = await save_document_file(content, str(current_user.id), safe_name)

            # Create DB record
            doc = Document(
                user_id=current_user.id,
                name=file.filename,
                original_name=file.filename,
                file_type=file_type,
                size_bytes=len(content),
                storage_path=storage_path,
                status="processing",
                file_hash=file_hash,
            )
            db.add(doc)
            await db.flush()
            await db.commit()
            await db.refresh(doc)

            # Log analytics
            await log_event(db, str(current_user.id), "upload", {
                "document_id": str(doc.id),
                "name": file.filename,
                "size_bytes": len(content),
                "file_type": file_type,
            })

            # Background indexing
            background_tasks.add_task(
                index_document_background,
                db=None,  # Will create own session
                document_id=str(doc.id),
                user_id=str(current_user.id),
                file_path=storage_path,
                file_type=file_type,
                doc_name=file.filename,
            )

            results.append({"name": file.filename, "status": "processing", "document": doc.to_dict()})

        except HTTPException as e:
            results.append({"name": file.filename, "status": "error", "message": e.detail})
        except Exception as e:
            results.append({"name": file.filename, "status": "error", "message": str(e)})

    return {"results": results, "count": len(results)}


@router.get("")
async def list_documents(
    q: str = Query("", description="Search query"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    docs = await get_user_documents(db, str(current_user.id), query=q)
    return {"documents": docs, "count": len(docs)}


class RenameRequest(BaseModel):
    name: str


@router.patch("/{document_id}/rename")
async def rename_document(
    document_id: str,
    body: RenameRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(document_id),
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.name = body.name.strip()
    await db.commit()
    return {"ok": True, "document": doc.to_dict()}


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(document_id),
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from FAISS
    from backend.rag.vector_store import get_user_store
    store = get_user_store(str(current_user.id))
    store.delete_document(document_id)

    # Remove file from disk
    try:
        Path(doc.storage_path).unlink(missing_ok=True)
    except Exception:
        pass

    # Log and delete
    await log_event(db, str(current_user.id), "delete", {"document_id": document_id})
    await db.delete(doc)
    await db.commit()
    return {"ok": True}


@router.get("/{document_id}/download")
async def download_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(document_id),
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = Path(doc.storage_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    await log_event(db, str(current_user.id), "download", {"document_id": document_id})
    return FileResponse(
        path=str(file_path),
        filename=doc.original_name,
        media_type="application/octet-stream",
    )


@router.get("/{document_id}/preview")
async def preview_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(document_id),
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        from backend.utils.text_extraction import extract_text, clean_text
        text = extract_text(doc.storage_path, doc.file_type)
        preview = clean_text(text)[:3000]  # First 3000 chars
    except Exception as e:
        preview = f"Preview unavailable: {e}"

    return {"document": doc.to_dict(), "preview": preview}


@router.get("/{document_id}/status")
async def document_status(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(document_id),
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": doc.status, "chunk_count": doc.chunk_count, "error": doc.error_message}
