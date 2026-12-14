from collections.abc import Iterable, Mapping, Sequence
from math import log2, sqrt


def precision_at_k(
    recommended: Sequence[int], relevant: set[int], k: int
) -> float:
    if k <= 0:
        return 0.0
    return sum(item in relevant for item in recommended[:k]) / k


def recall_at_k(
    recommended: Sequence[int], relevant: set[int], k: int
) -> float:
    if k <= 0 or not relevant:
        return 0.0
    return sum(item in relevant for item in recommended[:k]) / len(relevant)


def ndcg_at_k(
    recommended: Sequence[int], relevant: set[int], k: int
) -> float:
    if k <= 0 or not relevant:
        return 0.0
    dcg = sum(
        1 / log2(rank + 2)
        for rank, item in enumerate(recommended[:k])
        if item in relevant
    )
    ideal_length = min(len(relevant), k)
    ideal_dcg = sum(1 / log2(rank + 2) for rank in range(ideal_length))
    return dcg / ideal_dcg if ideal_dcg else 0.0


def average_precision_at_k(
    recommended: Sequence[int], relevant: set[int], k: int
) -> float:
    if k <= 0 or not relevant:
        return 0.0
    hits = 0
    total = 0.0
    for rank, item in enumerate(recommended[:k], start=1):
        if item in relevant:
            hits += 1
            total += hits / rank
    return total / min(len(relevant), k)


def catalog_coverage(
    recommendation_lists: Iterable[Sequence[int]], catalog_size: int
) -> float:
    if catalog_size <= 0:
        return 0.0
    unique_items = {
        item for recommendations in recommendation_lists for item in recommendations
    }
    return len(unique_items) / catalog_size


def diversity_at_k(
    recommended: Sequence[int],
    categories: Mapping[int, int],
    similarities: Mapping[tuple[int, int], float] | None = None,
) -> float:
    items = list(recommended)
    if len(items) < 2:
        return 0.0
    distances = []
    for left_index, left in enumerate(items):
        for right in items[left_index + 1 :]:
            similarity = (
                similarities.get((left, right), similarities.get((right, left), 0.0))
                if similarities is not None
                else (1.0 if categories.get(left) == categories.get(right) else 0.0)
            )
            distances.append(1.0 - similarity)
    return sum(distances) / len(distances)


def rating_errors(actual: Sequence[float], predicted: Sequence[float]) -> dict[str, float]:
    if len(actual) == 0 or len(actual) != len(predicted):
        return {"rmse": 0.0, "mae": 0.0}
    errors = [prediction - target for target, prediction in zip(actual, predicted)]
    return {
        "rmse": sqrt(sum(error**2 for error in errors) / len(errors)),
        "mae": sum(abs(error) for error in errors) / len(errors),
    }
