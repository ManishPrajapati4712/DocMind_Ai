"""
Analytics routes: dashboard stats, trends, topics, storage.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import get_db, User
from backend.auth.dependencies import get_current_user
from backend.services.analytics_service import (
    get_dashboard_stats, get_upload_trend, get_activity_trend,
    get_language_distribution, get_recent_activity,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = await get_dashboard_stats(db, str(current_user.id))
    return stats


@router.get("/trends/uploads")
async def upload_trends(
    days: int = 7,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    trend = await get_upload_trend(db, str(current_user.id), days=days)
    return {"trend": trend}


@router.get("/trends/activity")
async def activity_trends(
    weeks: int = 4,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    trend = await get_activity_trend(db, str(current_user.id), weeks=weeks)
    return {"trend": trend}


@router.get("/languages")
async def language_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dist = await get_language_distribution(db, str(current_user.id))
    return {"distribution": dist}


@router.get("/activity/recent")
async def recent_activity(
    limit: int = 10,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    events = await get_recent_activity(db, str(current_user.id), limit=limit)
    return {"events": events}
