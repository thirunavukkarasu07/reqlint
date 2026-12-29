"""Quality score: 100 minus weighted penalties per requirement; document score = average."""
WEIGHTS = {"conflict": 30, "not_testable": 25, "no_measurable_value": 20, "vague_term": 15, "compound": 15}
DEFAULT_WEIGHT = 10


def requirement_score(defects: list[dict]) -> int:
    penalty = 0
    seen = set()
    for d in defects:
        key = (d["type"], d["span"][0])
        if key in seen:
            continue
        seen.add(key)
        penalty += WEIGHTS.get(d["type"], DEFAULT_WEIGHT)
    return max(0, 100 - penalty)


def document_score(req_scores: list[int]) -> int:
    return round(sum(req_scores) / len(req_scores)) if req_scores else 100
