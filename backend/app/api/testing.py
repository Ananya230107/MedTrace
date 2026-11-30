from typing import Any

from fastapi import APIRouter


router = APIRouter(tags=["testing allocation"])


@router.get("/api/testing/priorities")
def testing_priorities():
    return [
        {
            "batch_id": "batch-D650842",
            "priority": 0.82,
            "evidence": "Independent complaint cluster; synthetic evaluation data",
            "cost": 3,
        },
        {
            "batch_id": "batch-CRX2501",
            "priority": 0.31,
            "evidence": "Low complaint density",
            "cost": 2,
        },
    ]


@router.post("/api/testing/optimise")
def optimize_testing(payload: dict[str, Any]):
    budget = max(0, int(payload.get("budget", 5)))
    candidates = [
        {"id": "batch-D650842", "score": 0.82, "cost": 3, "cluster": "packaging"},
        {"id": "batch-CRX2501", "score": 0.31, "cost": 2, "cluster": "unreported"},
        {"id": "batch-AZT5001", "score": 0.58, "cost": 2, "cluster": "substance"},
    ]
    selected = []
    remaining = budget
    used_clusters = set()
    for candidate in sorted(candidates, key=lambda item: item["score"], reverse=True):
        if candidate["cost"] <= remaining and candidate["cluster"] not in used_clusters:
            selected.append(candidate)
            remaining -= candidate["cost"]
            used_clusters.add(candidate["cluster"])
    return {
        "budget": budget,
        "selected": selected,
        "method": "diversified greedy constrained optimisation",
        "evaluation_label": "Synthetic/demo until real outcomes are available",
    }
