"""Admin endpoints for self-hosted operators.

The single endpoint here streams the SQLite database file as an attachment so
operators can take portable backups without shelling into the container.
Postgres deployments must use their own backup tooling (pg_dump, snapshots).
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..config import get_config
from ..config.models import Config
from .auth import require_basic_auth


router = APIRouter(tags=["admin"])


@router.get("/admin/backup")
async def download_backup(
    cfg: Config = Depends(get_config),
    _: str = Depends(require_basic_auth),
) -> FileResponse:
    if cfg.storage.provider != "sqlite":
        raise HTTPException(
            status_code=400,
            detail={
                "error": "backup_not_supported",
                "reason": "Only SQLite deployments expose a one-click backup. "
                "For Postgres, use pg_dump or your provider's snapshot feature.",
            },
        )
    path = Path(cfg.storage.sqlite.path)
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail={"error": "db_not_found", "path": str(path)},
        )
    return FileResponse(
        path=str(path),
        media_type="application/octet-stream",
        filename=path.name,
    )
