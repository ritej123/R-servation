from collections.abc import Iterable

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class ContentRecommender:
    """TF-IDF similarity over category, tags, and description."""

    def __init__(self, places: Iterable):
        place_list = list(places)
        self.place_ids = [int(place.pk) for place in place_list]
        self.place_names = {int(place.pk): place.name for place in place_list}
        self.category_ids = {
            int(place.pk): int(place.category_id) for place in place_list
        }
        documents = [
            " ".join(
                filter(
                    None,
                    (
                        place.category.name,
                        getattr(place, "tags", ""),
                        place.description,
                    ),
                )
            )
            for place in place_list
        ]
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=10000)
        self.matrix = (
            self.vectorizer.fit_transform(documents)
            if documents
            else None
        )
        self.index_by_id = {
            place_id: index for index, place_id in enumerate(self.place_ids)
        }

    def similar_scores(self, place_id: int) -> dict[int, float]:
        index = self.index_by_id.get(int(place_id))
        if index is None or self.matrix is None:
            return {}
        row = cosine_similarity(self.matrix[index], self.matrix).ravel()
        return {
            self.place_ids[item_index]: float(score)
            for item_index, score in enumerate(row)
            if item_index != index
        }

    def user_scores(
        self,
        user_id: int | None,
        interactions: pd.DataFrame,
        preference_category_ids: Iterable[int] = (),
    ) -> dict[int, float]:
        if self.matrix is None:
            return {}

        profile_rows = interactions[
            interactions["user_id"] == user_id
        ] if user_id is not None else interactions.iloc[0:0]
        indices: list[int] = []
        weights: list[float] = []
        if not profile_rows.empty:
            liked = profile_rows[
                (profile_rows["rating"].fillna(0) >= 4)
                | (profile_rows["booking_count"] > 0)
            ]
            if liked.empty:
                liked = profile_rows
            for row in liked.itertuples():
                index = self.index_by_id.get(int(row.place_id))
                if index is not None:
                    indices.append(index)
                    weights.append(max(0.1, (float(row.interaction_score) - 1) / 4))

        if not indices:
            preferred_categories = set(map(int, preference_category_ids))
            indices = [
                index
                for index, place_id in enumerate(self.place_ids)
                if self.category_ids.get(place_id) in preferred_categories
            ]
            weights = [1.0] * len(indices)
        if not indices:
            return {}

        profile = self.matrix[indices].multiply(np.asarray(weights)[:, None]).sum(axis=0)
        profile = np.asarray(profile)
        similarities = cosine_similarity(profile, self.matrix).ravel()
        return {
            place_id: float(similarities[index])
            for index, place_id in enumerate(self.place_ids)
        }

    def most_similar_liked_place(
        self,
        candidate_id: int,
        user_id: int,
        interactions: pd.DataFrame,
    ) -> tuple[str, float] | None:
        candidate_index = self.index_by_id.get(int(candidate_id))
        if candidate_index is None or self.matrix is None:
            return None
        liked_rows = interactions[
            (interactions["user_id"] == user_id)
            & (
                (interactions["rating"].fillna(0) >= 4)
                | (interactions["booking_count"] > 0)
            )
        ]
        liked_pairs = [
            (int(row.place_id), self.index_by_id[int(row.place_id)])
            for row in liked_rows.itertuples()
            if int(row.place_id) in self.index_by_id
        ]
        if not liked_pairs:
            return None
        liked_indices = [index for _, index in liked_pairs]
        scores = cosine_similarity(
            self.matrix[candidate_index], self.matrix[liked_indices]
        ).ravel()
        best_index = int(np.argmax(scores))
        liked_place_id = liked_pairs[best_index][0]
        return self.place_names.get(liked_place_id, "un lieu favori"), float(
            scores[best_index]
        )
