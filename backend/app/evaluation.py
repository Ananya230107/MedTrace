from random import Random
from statistics import mean

from rapidfuzz import fuzz


def entity_resolution_metrics():
    cases = [
        ("GlaxoSmithKline Pharmaceuticals Limited", "GlaxoSmithKline Pharmaceuticals Limited", True),
        ("Micro Labs Limited", "Micro Labs Limited", True),
        ("Alembic Pharma", "Alembic Pharmaceuticals Limited", True),
        ("Apollo Hospitals", "Apollo Pharmacy", False),
        ("Sun Pharmaceuticals", "Micro Labs Limited", False),
    ]
    exact = []
    fuzzy = []
    for left, right, expected in cases:
        exact.append(left.lower() == right.lower())
        fuzzy.append(fuzz.WRatio(left, right) >= 78)

    def scores(predictions):
        tp = sum(p and case[2] for p, case in zip(predictions, cases))
        fp = sum(p and not case[2] for p, case in zip(predictions, cases))
        fn = sum(not p and case[2] for p, case in zip(predictions, cases))
        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3), "false_associations": fp}

    return {"exact": scores(exact), "fuzzy": scores(fuzzy), "evaluation_type": "small manually labelled demo set"}


def testing_allocation_evaluation(seed=42):
    candidates = [
        {"id": "A", "score": 0.82, "cost": 3, "outcome": 1},
        {"id": "B", "score": 0.31, "cost": 2, "outcome": 0},
        {"id": "C", "score": 0.58, "cost": 2, "outcome": 1},
        {"id": "D", "score": 0.44, "cost": 1, "outcome": 0},
    ]
    budget = 5
    rng = Random(seed)

    def score_selection(selection):
        cost = sum(item["cost"] for item in selection)
        benefit = sum(item["score"] * item["outcome"] for item in selection)
        return {"selected": [item["id"] for item in selection], "cost": cost, "benefit": round(benefit, 3)} if cost <= budget else {"selected": [], "cost": cost, "benefit": 0}

    random_selection = rng.sample(candidates, 2)
    popularity_selection = sorted(candidates, key=lambda item: item["score"], reverse=True)[:2]
    constrained = []
    remaining = budget
    for item in sorted(candidates, key=lambda item: item["score"], reverse=True):
        if item["cost"] <= remaining:
            constrained.append(item)
            remaining -= item["cost"]

    return {
        "random": score_selection(random_selection),
        "popularity": score_selection(popularity_selection),
        "constrained": score_selection(constrained),
        "evaluation_type": "synthetic outcomes",
    }


if __name__ == "__main__":
    import json
    print(json.dumps({"entity_resolution": entity_resolution_metrics(), "testing_allocation": testing_allocation_evaluation()}, indent=2))
