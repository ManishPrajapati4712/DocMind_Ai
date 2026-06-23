"""
Profile routes: view, edit, avatar upload, change password, delete account.
"""
import uuid
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

import aiofiles

from backend.models import get_db, User
from backend.auth.dependencies import get_current_user
from backend.auth.hashing import hash_password, verify_password
from backend.config import settings

router = APIRouter(prefix="/profile", tags=["profile"])

AVATAR_DIR = Path(settings.UPLOAD_DIR) / "avatars"


@router.get("")
async def get_profile(current_user: User = Depends(get_current_user)):
    return {"user": current_user.to_dict()}


class UpdateProfileRequest(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None


@router.patch("")
async def update_profile(
    body: UpdateProfileRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if body.full_name:
        current_user.full_name = body.full_name.strip()
    if body.email:
        # Check email uniqueness
        existing = await db.execute(
            select(User).where(User.email == body.email, User.id != current_user.id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already in use")
        current_user.email = body.email
    await db.commit()
    await db.refresh(current_user)
    return {"user": current_user.to_dict()}


@router.post("/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Validate image type
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:  # 5 MB limit
        raise HTTPException(status_code=413, detail="Image too large (max 5 MB)")

    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename).suffix if file.filename else ".jpg"
    filename = f"{current_user.id}{ext}"
    file_path = AVATAR_DIR / filename

    async with aiofiles.open(str(file_path), "wb") as f:
        await f.write(content)

    # Store relative URL
    avatar_url = f"/uploads/avatars/{filename}"
    current_user.avatar_url = avatar_url
    await db.commit()
    return {"avatar_url": avatar_url}


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(body.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if len(body.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    current_user.password_hash = hash_password(body.new_password)
    await db.commit()
    return {"ok": True}


class DeleteAccountRequest(BaseModel):
    password: str


@router.delete("")
async def delete_account(
    body: DeleteAccountRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(body.password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect password")

    # Remove FAISS index
    try:
        from backend.rag.vector_store import _user_index_path
        import shutil
        idx_dir = _user_index_path(str(current_user.id))
        shutil.rmtree(str(idx_dir.parent / str(current_user.id)), ignore_errors=True)
    except Exception:
        pass

    current_user.is_active = False
    await db.commit()
    return {"ok": True}
