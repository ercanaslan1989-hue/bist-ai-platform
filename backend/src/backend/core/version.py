"""Uygulama sürüm bilgisi endpoint'i."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from bist_shared.config import Settings, get_settings
from bist_shared.constants import APP_VERSION

router = APIRouter(tags=["version"])


@router.get("/version", summary="Uygulama sürüm ve ortam bilgisi")
async def get_version(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Uygulama adı, sürüm numarası ve çalıştığı ortamı döner."""
    return {
        "name": settings.app_name,
        "version": APP_VERSION,
        "environment": settings.app_env.value,
    }


__all__ = ["router"]
