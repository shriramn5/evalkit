from fastapi import APIRouter

VERSION = "1.0.0"

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": VERSION}
