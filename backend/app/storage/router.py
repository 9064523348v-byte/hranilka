from fastapi import APIRouter

router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/status")
async def storage_status() -> dict[str, str]:
    return {"module": "storage", "status": "not_implemented"}
