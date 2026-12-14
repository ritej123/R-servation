from collections.abc import Iterable
from typing import Any

import pandas as pd


class PopularityRecommender:
    """Bayesian-smoothed average rating for every item in the catalog."""

    def __init__(self, prior_weight: float = 5.0):
        self.prior_weight = prior_weight
        self.global_mean = 3.5
        self.scores: dict[int, float] = {}
        self.ratings: dict[int, tuple[float, int]] = {}

    def fit(
        self,
        interactions: pd.DataFrame,
        place_ids: Iterable[int],
    ) -> "PopularityRecommender":
        rated = interactions.dropna(subset=["rating"])
        if not rated.empty:
            self.global_mean = float(rated["rating"].mean())

        grouped: dict[int, tuple[float, int]] = {}
        if not rated.empty:
            grouped = {
                int(place_id): (float(row["mean"]), int(row["count"]))
                for place_id, row in rated.groupby("place_id")["rating"]
                .agg(["mean", "count"])
                .iterrows()
            }

        for place_id in place_ids:
            average, count = grouped.get(int(place_id), (self.global_mean, 0))
            bayesian = (
                count * average + self.prior_weight * self.global_mean
            ) / (count + self.prior_weight)
            self.ratings[int(place_id)] = (average, count)
            self.scores[int(place_id)] = bayesian / 5.0
        return self

    def score_for(self, place_id: int) -> float:
        return self.scores.get(int(place_id), self.global_mean / 5.0)

    def rating_for(self, place_id: int) -> tuple[float, int]:
        return self.ratings.get(
            int(place_id), (self.global_mean, 0)
        )

    def recommend(self, k: int = 10) -> list[dict[str, Any]]:
        return [
            {"place_id": place_id, "score": score}
            for place_id, score in sorted(
                self.scores.items(), key=lambda item: (-item[1], item[0])
            )[:k]
        ]
