from fastapi import APIRouter


router = APIRouter(tags=["notifications"])


@router.get("/api/notifications")
def notifications():
    return [
        {
            "id": "notice-1",
            "type": "demo",
            "message": "D650842 has a synthetic alert record. This is not a confirmed real-world recall.",
            "batch_id": "batch-D650842",
        }
    ]
