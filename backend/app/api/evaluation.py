from fastapi import APIRouter

from ..evaluation import entity_resolution_metrics, testing_allocation_evaluation


router = APIRouter(tags=["evaluation"])


@router.get("/api/evaluation")
def evaluation():
    return {
        "entity_resolution": entity_resolution_metrics(),
        "testing_allocation": testing_allocation_evaluation(),
        "status": "labelled synthetic and manually defined evaluation data",
    }
