import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.neighbors import NearestNeighbors


def _scale_scores(values: np.ndarray) -> np.ndarray:
    if values.size == 0:
        return values
    minimum = float(values.min())
    maximum = float(values.max())
    if maximum <= minimum:
        return np.zeros_like(values, dtype=float)
    return (values - minimum) / (maximum - minimum)


class CollaborativeRecommender:
    """Item-item cosine neighbours blended with a truncated-SVD estimate."""

    def __init__(self, n_components: int = 20, neighbors: int = 12):
        self.n_components = n_components
        self.neighbor_count = neighbors
        self.user_ids: list[int] = []
        self.place_ids: list[int] = []
        self.user_index: dict[int, int] = {}
        self.place_index: dict[int, int] = {}
        self.matrix = csr_matrix((0, 0), dtype=float)
        self.knn = None
        self.svd = None
        self.user_factors = None

    def fit(self, interactions: pd.DataFrame) -> "CollaborativeRecommender":
        if interactions.empty:
            return self
        self.user_ids = sorted(map(int, interactions["user_id"].unique()))
        self.place_ids = sorted(map(int, interactions["place_id"].unique()))
        self.user_index = {user_id: i for i, user_id in enumerate(self.user_ids)}
        self.place_index = {place_id: i for i, place_id in enumerate(self.place_ids)}

        rows = interactions["user_id"].map(self.user_index).to_numpy()
        columns = interactions["place_id"].map(self.place_index).to_numpy()
        values = interactions["interaction_score"].astype(float).to_numpy()
        self.matrix = csr_matrix(
            (values, (rows, columns)),
            shape=(len(self.user_ids), len(self.place_ids)),
        )
        if len(self.place_ids) >= 2:
            self.knn = NearestNeighbors(
                metric="cosine",
                algorithm="brute",
                n_neighbors=min(self.neighbor_count, len(self.place_ids)),
            ).fit(self.matrix.T)

        minimum_dimension = min(self.matrix.shape)
        if minimum_dimension >= 2:
            components = min(self.n_components, minimum_dimension - 1)
            self.svd = TruncatedSVD(
                n_components=components,
                n_iter=7,
                random_state=42,
            )
            self.user_factors = self.svd.fit_transform(self.matrix)
        return self

    def scores_for_user(self, user_id: int) -> dict[int, float]:
        user_row = self.user_index.get(int(user_id))
        if user_row is None or not self.place_ids:
            return {}

        item_scores = np.zeros(len(self.place_ids), dtype=float)
        item_weights = np.zeros(len(self.place_ids), dtype=float)
        user_items = self.matrix.getrow(user_row)
        if self.knn is not None:
            for item_index, strength in zip(user_items.indices, user_items.data):
                distances, neighbours = self.knn.kneighbors(
                    self.matrix.T.getrow(item_index),
                    n_neighbors=min(self.neighbor_count, len(self.place_ids)),
                )
                for distance, neighbour in zip(distances[0], neighbours[0]):
                    if neighbour == item_index:
                        continue
                    similarity = max(0.0, 1.0 - float(distance))
                    item_scores[neighbour] += similarity * float(strength)
                    item_weights[neighbour] += similarity
        if item_weights.any():
            item_scores = np.divide(
                item_scores,
                item_weights,
                out=np.zeros_like(item_scores),
                where=item_weights > 0,
            )

        svd_scores = np.zeros(len(self.place_ids), dtype=float)
        if self.svd is not None and self.user_factors is not None:
            svd_scores = self.user_factors[user_row] @ self.svd.components_

        item_scores = _scale_scores(item_scores)
        svd_scores = _scale_scores(svd_scores)
        if self.knn is not None and self.svd is not None:
            combined = (item_scores + svd_scores) / 2
        elif self.knn is not None:
            combined = item_scores
        else:
            combined = svd_scores
        return {
            place_id: float(combined[index])
            for index, place_id in enumerate(self.place_ids)
        }

    def predict_rating(self, user_id: int, place_id: int) -> float | None:
        user_row = self.user_index.get(int(user_id))
        place_column = self.place_index.get(int(place_id))
        if (
            user_row is None
            or place_column is None
            or self.svd is None
            or self.user_factors is None
        ):
            return None
        prediction = float(
            self.user_factors[user_row]
            @ self.svd.components_[:, place_column]
        )
        return min(5.0, max(1.0, prediction))
