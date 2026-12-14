from itertools import product
from math import exp
from pathlib import Path
from typing import Any

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from django.conf import settings
from django.db.models import Avg, Count

from places.models import Place
from places.views import haversine_km
from recommendations.models import UserPreference

from .collaborative import CollaborativeRecommender
from .content import ContentRecommender
from .data import build_interaction_frame
from .metrics import (
    average_precision_at_k,
    catalog_coverage,
    diversity_at_k,
    ndcg_at_k,
    precision_at_k,
    rating_errors,
    recall_at_k,
)
from .popularity import PopularityRecommender

MODEL_NAMES = ("popularite", "contenu", "collaboratif", "hybride")


def temporal_holdout(
    interactions: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Keep each user's last event for validation, including cold-start users."""
    train_rows = []
    validation_rows = []
    eligible = []
    if interactions.empty:
        return interactions.copy(), interactions.copy(), interactions.copy()

    ordered = interactions.sort_values(
        ["timestamp", "place_id"], na_position="last", kind="stable"
    )
    for _, user_rows in ordered.groupby("user_id", sort=True):
        if len(user_rows) == 1:
            held_out = user_rows.iloc[-1].to_dict()
            validation_rows.append(held_out)
            eligible.extend(user_rows.to_dict("records"))
            continue
        train_rows.extend(user_rows.iloc[:-1].to_dict("records"))
        held_out = user_rows.iloc[-1].to_dict()
        validation_rows.append(held_out)
        eligible.extend(user_rows.to_dict("records"))
    return (
        pd.DataFrame.from_records(train_rows, columns=interactions.columns),
        pd.DataFrame.from_records(validation_rows, columns=interactions.columns),
        pd.DataFrame.from_records(eligible, columns=interactions.columns),
    )


def evaluate_recommender(k: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    interactions = build_interaction_frame()
    train, validation, _ = temporal_holdout(interactions)
    places = list(
        Place.objects.select_related("category").annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews"),
        )
    )
    place_ids = [int(place.pk) for place in places]
    categories = {
        int(place.pk): int(place.category_id)
        for place in places
    }

    popularity = PopularityRecommender().fit(train, place_ids)
    content = ContentRecommender(places)
    collaborative = CollaborativeRecommender().fit(train)
    weights = getattr(
        settings,
        "RECOMMENDATION_WEIGHTS",
        {"alpha": 0.35, "beta": 0.30, "gamma": 0.20, "delta": 0.15},
    )
    min_interactions = getattr(settings, "RECOMMENDATION_MIN_INTERACTIONS", 5)
    preferences = {
        preference.user_id: preference
        for preference in UserPreference.objects.prefetch_related(
            "favorite_categories"
        )
    }

    user_evaluations = []
    actual_ratings = []
    predicted_ratings = []
    for held_out in validation.to_dict("records"):
        user_id = int(held_out["user_id"])
        target_id = int(held_out["place_id"])
        if pd.notna(held_out["rating"]):
            prediction = collaborative.predict_rating(user_id, target_id)
            if prediction is not None:
                actual_ratings.append(float(held_out["rating"]))
                predicted_ratings.append(prediction)

        user_train = train[train["user_id"] == user_id]
        seen = set(map(int, user_train["place_id"]))
        candidates = [place_id for place_id in place_ids if place_id not in seen]
        preference = preferences.get(user_id)
        category_ids = (
            list(preference.favorite_categories.values_list("pk", flat=True))
            if preference
            else []
        )
        content_scores = content.user_scores(user_id, train, category_ids)
        collaborative_scores = collaborative.scores_for_user(user_id)
        distance_scores: dict[int, float] = {}
        if preference:
            distance_scores = {
                int(place.pk): exp(
                    -haversine_km(
                        preference.home_latitude,
                        preference.home_longitude,
                        place.latitude,
                        place.longitude,
                    )
                    / 12
                )
                for place in places
            }

        cold = len(user_train) < min_interactions
        active = (
            {"beta", "gamma", "delta"}
            if cold
            else {"alpha", "beta", "gamma", "delta"}
        )
        if not content_scores or max(content_scores.values(), default=0) <= 0:
            active.discard("beta")
        if not collaborative_scores:
            active.discard("alpha")
        if not distance_scores:
            active.discard("delta")
        active_weights = {key: weights[key] for key in active}
        total_weight = sum(active_weights.values()) or 1.0
        components = {
            place_id: {
                "alpha": collaborative_scores.get(place_id, 0.0),
                "beta": content_scores.get(place_id, 0.0),
                "gamma": popularity.score_for(place_id),
                "delta": distance_scores.get(place_id, 0.0),
            }
            for place_id in candidates
        }

        model_scores = {
            "popularite": {
                place_id: popularity.score_for(place_id) for place_id in candidates
            },
            "contenu": content_scores,
            "collaboratif": collaborative_scores,
            "hybride": {
                place_id: sum(
                    active_weights[key] * components[place_id][key]
                    for key in active_weights
                )
                / total_weight
                for place_id in candidates
            },
        }
        recommendations = {
            name: _rank(scores, candidates, k)
            for name, scores in model_scores.items()
        }
        relevant = (
            target_id
            if (
                (pd.notna(held_out["rating"]) and held_out["rating"] >= 4)
                or held_out["booking_count"] > 0
            )
            else None
        )
        activity_count = len(interactions[interactions["user_id"] == user_id])
        segment = _activity_segment(activity_count)
        user_evaluations.append(
            {
                "user_id": user_id,
                "target": relevant,
                "segment": segment,
                "recommendations": recommendations,
                "components": components,
                "active": active,
            }
        )

    rows = []
    for model_name in MODEL_NAMES:
        rows.extend(
            _metric_rows(
                model_name,
                user_evaluations,
                categories,
                len(place_ids),
                k,
                segments=("all", "0-2", "3-10", ">10"),
            )
        )

    svd_errors = rating_errors(actual_ratings, predicted_ratings)
    for row in rows:
        if row["model"] == "collaboratif":
            row["rmse"] = round(svd_errors["rmse"], 4)
            row["mae"] = round(svd_errors["mae"], 4)

    metric_frame = pd.DataFrame(rows)
    grid_frame = _grid_search(user_evaluations, categories, len(place_ids), k)
    return metric_frame, grid_frame


def _rank(
    scores: dict[int, float], candidates: list[int], k: int
) -> list[int]:
    return sorted(
        candidates,
        key=lambda place_id: (-scores.get(place_id, 0.0), place_id),
    )[:k]


def _metric_rows(
    model_name: str,
    evaluations: list[dict[str, Any]],
    categories: dict[int, int],
    catalog_size: int,
    k: int,
    segments: tuple[str, ...],
) -> list[dict[str, Any]]:
    rows = []
    for segment in segments:
        selected = [
            item
            for item in evaluations
            if segment == "all" or item["segment"] == segment
        ]
        measured = [item for item in selected if item["target"] is not None]
        recs = [
            item["recommendations"][model_name]
            for item in selected
        ]
        metric_values = {
            "precision": [],
            "recall": [],
            "ndcg": [],
            "map": [],
        }
        for item in measured:
            recommended = item["recommendations"][model_name]
            relevant = {int(item["target"])}
            metric_values["precision"].append(
                precision_at_k(recommended, relevant, k)
            )
            metric_values["recall"].append(recall_at_k(recommended, relevant, k))
            metric_values["ndcg"].append(ndcg_at_k(recommended, relevant, k))
            metric_values["map"].append(
                average_precision_at_k(recommended, relevant, k)
            )
        rows.append(
            {
                "model": model_name,
                "activity": segment,
                "users": len(selected),
                "evaluated_users": len(measured),
                "precision_at_k": _mean(metric_values["precision"]),
                "recall_at_k": _mean(metric_values["recall"]),
                "ndcg_at_k": _mean(metric_values["ndcg"]),
                "map_at_k": _mean(metric_values["map"]),
                "catalog_coverage": catalog_coverage(recs, catalog_size),
                "diversity": _mean(
                    [
                        diversity_at_k(recommendations, categories)
                        for recommendations in recs
                    ]
                ),
                "rmse": 0.0,
                "mae": 0.0,
            }
        )
    return rows


def _grid_search(
    evaluations: list[dict[str, Any]],
    categories: dict[int, int],
    catalog_size: int,
    k: int,
) -> pd.DataFrame:
    step = 0.25
    weight_values = [index * step for index in range(5)]
    rows = []
    for alpha, beta, gamma, delta in product(weight_values, repeat=4):
        if abs(alpha + beta + gamma + delta - 1.0) > 1e-8:
            continue
        scores_by_user = []
        recommendations_by_user = []
        for item in evaluations:
            recommendation_scores = {}
            for place_id, components in item["components"].items():
                active = item["active"]
                component_weights = {
                    "alpha": alpha,
                    "beta": beta,
                    "gamma": gamma,
                    "delta": delta,
                }
                usable = {
                    key: component_weights[key]
                    for key in active
                    if component_weights[key] > 0
                }
                total = sum(usable.values())
                recommendation_scores[place_id] = (
                    sum(usable[key] * components[key] for key in usable) / total
                    if total
                    else components["gamma"]
                )
            ranked = _rank(
                recommendation_scores,
                list(recommendation_scores),
                k,
            )
            recommendations_by_user.append(ranked)
            if item["target"] is not None:
                scores_by_user.append(
                    ndcg_at_k(ranked, {int(item["target"])}, k)
                )
        rows.append(
            {
                "alpha": alpha,
                "beta": beta,
                "gamma": gamma,
                "delta": delta,
                "ndcg_at_k": _mean(scores_by_user),
                "catalog_coverage": catalog_coverage(
                    recommendations_by_user, catalog_size
                ),
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["ndcg_at_k", "catalog_coverage"], ascending=False
    )


def _activity_segment(count: int) -> str:
    if count <= 2:
        return "0-2"
    if count <= 10:
        return "3-10"
    return ">10"


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def write_evaluation_reports(
    metric_frame: pd.DataFrame,
    grid_frame: pd.DataFrame,
    output_directory: Path,
    k: int = 10,
) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    metric_path = output_directory / "evaluation_metrics.csv"
    grid_path = output_directory / "weight_search.csv"
    markdown_path = output_directory / "evaluation_metrics.md"
    plot_path = output_directory / "evaluation_metrics.png"
    metric_frame.to_csv(metric_path, index=False)
    grid_frame.to_csv(grid_path, index=False)

    overall = metric_frame[metric_frame["activity"] == "all"]
    table_columns = [
        "model",
        "precision_at_k",
        "recall_at_k",
        "ndcg_at_k",
        "map_at_k",
        "catalog_coverage",
        "diversity",
        "rmse",
        "mae",
    ]
    with markdown_path.open("w", encoding="utf-8", newline="\n") as report:
        report.write(f"# Recommender evaluation (K={k})\n\n")
        report.write("| " + " | ".join(table_columns) + " |\n")
        report.write("| " + " | ".join("---" for _ in table_columns) + " |\n")
        for row in overall[table_columns].to_dict("records"):
            report.write(
                "| "
                + " | ".join(str(row[column]) for column in table_columns)
                + " |\n"
            )
        report.write(
            "\nUser activity segments are available in `evaluation_metrics.csv`; "
            "weight search results are in `weight_search.csv`.\n"
        )

    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.bar(overall["model"], overall["ndcg_at_k"], color="#6758df")
    axis.set_title(f"NDCG@{k} par modèle")
    axis.set_ylabel("NDCG")
    axis.set_ylim(0, 1)
    axis.grid(axis="y", alpha=0.2)
    figure.tight_layout()
    figure.savefig(plot_path, dpi=140)
    plt.close(figure)
