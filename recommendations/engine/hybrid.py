from collections import defaultdict
from datetime import timedelta
from math import exp
from typing import Any

import pandas as pd
from django.conf import settings
from django.utils import timezone

from booking.models import Booking
from booking.services import generate_slots
from places.models import Place
from places.views import haversine_km
from recommendations.models import UserPreference

from .collaborative import CollaborativeRecommender
from .content import ContentRecommender
from .data import load_places
from .popularity import PopularityRecommender


def available_place_ids(places: list[Place], now=None) -> set[int]:
    """Keep only places with a genuinely free generated slot in the next 7 days."""
    now = now or timezone.now()
    deadline = now + timedelta(days=7)
    day_from = timezone.localdate(now)
    day_to = timezone.localdate(deadline) + timedelta(days=1)
    place_ids = [place.pk for place in places]
    bookings_by_place: dict[int, list[tuple[Any, Any]]] = defaultdict(list)

    booked_ranges = Booking.objects.filter(
        place_id__in=place_ids,
        status=Booking.Status.CONFIRMED,
        start__lt=deadline,
        end__gt=now,
    ).values_list("place_id", "start", "end")
    for place_id, start, end in booked_ranges:
        bookings_by_place[place_id].append((start, end))

    available = set()
    current_tz = timezone.get_current_timezone()
    for place in places:
        for start_naive, end_naive in generate_slots(place, day_from, day_to):
            slot_start = timezone.make_aware(start_naive, current_tz)
            slot_end = timezone.make_aware(end_naive, current_tz)
            if slot_start <= now or slot_start >= deadline:
                continue
            if not any(
                booking_start < slot_end and booking_end > slot_start
                for booking_start, booking_end in bookings_by_place[place.pk]
            ):
                available.add(place.pk)
                break
    return available


class HybridRecommender:
    """Combine collaboration, content, Bayesian popularity, and distance."""

    def __init__(
        self,
        interactions: pd.DataFrame,
        places: list[Place],
        weights: dict[str, float] | None = None,
        min_interactions: int | None = None,
        popularity_only: bool = False,
    ):
        self.interactions = interactions.copy()
        self.place_ids = [int(place.pk) for place in places]
        self.place_names = {int(place.pk): place.name for place in places}
        self.weights = weights or getattr(
            settings,
            "RECOMMENDATION_WEIGHTS",
            {"alpha": 0.35, "beta": 0.30, "gamma": 0.20, "delta": 0.15},
        )
        self.min_interactions = min_interactions or getattr(
            settings, "RECOMMENDATION_MIN_INTERACTIONS", 5
        )
        self.popularity = PopularityRecommender().fit(
            self.interactions, self.place_ids
        )
        self.popularity_only = popularity_only
        self.content = None
        self.collaborative = None
        if not popularity_only:
            self.content = ContentRecommender(places)
            self.collaborative = CollaborativeRecommender().fit(self.interactions)

    def recommend(
        self,
        user_id: int | None = None,
        lat: float | None = None,
        lng: float | None = None,
        k: int = 10,
    ) -> list[dict[str, Any]]:
        places = load_places()
        preference = (
            UserPreference.objects.filter(user_id=user_id)
            .prefetch_related("favorite_categories")
            .first()
            if user_id is not None
            else None
        )
        preference_category_ids = (
            list(preference.favorite_categories.values_list("pk", flat=True))
            if preference
            else []
        )
        if preference:
            lat = preference.home_latitude if lat is None else lat
            lng = preference.home_longitude if lng is None else lng

        free_ids = available_place_ids(places)
        seen_ids = set()
        user_interactions = self.interactions.iloc[0:0]
        if user_id is not None and not self.interactions.empty:
            user_interactions = self.interactions[
                self.interactions["user_id"] == user_id
            ]
            seen_ids = set(map(int, user_interactions["place_id"]))
        candidates = [
            place
            for place in places
            if place.pk in free_ids and place.pk not in seen_ids
        ]
        if not candidates:
            return []

        interaction_count = len(user_interactions)
        is_cold = user_id is None or interaction_count < self.min_interactions
        content_scores = (
            self.content.user_scores(
                user_id, self.interactions, preference_category_ids
            )
            if self.content is not None and user_id is not None
            else {}
        )
        collaborative_scores = (
            self.collaborative.scores_for_user(user_id)
            if self.collaborative is not None
            and user_id is not None
            and not is_cold
            else {}
        )

        active_weights = self._active_weights(
            user_id,
            is_cold,
            bool(content_scores and max(content_scores.values(), default=0) > 0),
            bool(collaborative_scores),
            lat is not None and lng is not None,
        )
        weight_total = sum(active_weights.values()) or 1.0
        results = []
        for place in candidates:
            distance = (
                haversine_km(lat, lng, place.latitude, place.longitude)
                if lat is not None and lng is not None
                else None
            )
            popularity_score = self.popularity.score_for(place.pk)
            content_score = content_scores.get(place.pk, 0.0)
            collaborative_score = collaborative_scores.get(place.pk, 0.0)
            proximity_score = exp(-distance / 12) if distance is not None else 0.0
            components = {
                "alpha": collaborative_score,
                "beta": content_score,
                "gamma": popularity_score,
                "delta": proximity_score,
            }
            score = sum(
                active_weights[key] * components[key]
                for key in active_weights
            ) / weight_total
            results.append(
                self._serialize_place(
                    place,
                    score,
                    distance,
                    user_id,
                    preference_category_ids,
                    content_score,
                )
            )
        return sorted(
            results, key=lambda result: (-result["score"], result["place_id"])
        )[:k]

    def recommend_similar(
        self,
        place_id: int,
        k: int = 4,
        lat: float | None = None,
        lng: float | None = None,
    ) -> list[dict[str, Any]]:
        places = load_places()
        source = next((place for place in places if place.pk == place_id), None)
        if source is None:
            return []
        free_ids = available_place_ids(places)
        content_scores = (
            self.content.similar_scores(place_id) if self.content else {}
        )
        candidates = [
            place
            for place in places
            if place.pk != place_id and place.pk in free_ids
        ]
        results = []
        for place in candidates:
            similarity = content_scores.get(place.pk, 0.0)
            if not content_scores:
                similarity = 1.0 if place.category_id == source.category_id else 0.0
            distance = (
                haversine_km(lat, lng, place.latitude, place.longitude)
                if lat is not None and lng is not None
                else None
            )
            score = 0.65 * similarity + 0.35 * self.popularity.score_for(place.pk)
            reasons = [f"Similaire à {source.name}"]
            if distance is not None:
                reasons.append(f"À {distance:.1f} km")
            results.append(
                self._serialize_place(
                    place,
                    score,
                    distance,
                    None,
                    [],
                    similarity,
                    reasons=reasons,
                )
            )
        return sorted(
            results, key=lambda result: (-result["score"], result["place_id"])
        )[:k]

    def _active_weights(
        self,
        user_id: int | None,
        is_cold: bool,
        has_content: bool,
        has_collaborative: bool,
        has_location: bool,
    ) -> dict[str, float]:
        if user_id is None:
            active = {"gamma": self.weights.get("gamma", 0.2)}
        elif is_cold:
            active = {
                "beta": self.weights.get("beta", 0.3),
                "gamma": self.weights.get("gamma", 0.2),
            }
        else:
            active = {
                key: self.weights.get(key, 0.0)
                for key in ("alpha", "beta", "gamma")
            }
        if "beta" in active and not has_content:
            active.pop("beta")
        if "alpha" in active and not has_collaborative:
            active.pop("alpha")
        if has_location:
            active["delta"] = self.weights.get("delta", 0.15)
        return active or {"gamma": 1.0}

    def _serialize_place(
        self,
        place: Place,
        score: float,
        distance: float | None,
        user_id: int | None,
        preference_category_ids: list[int],
        content_score: float,
        reasons: list[str] | None = None,
    ) -> dict[str, Any]:
        average = float(place.avg_rating) if place.avg_rating is not None else None
        review_count = int(place.review_count)
        if reasons is None:
            reasons = []
            if (
                user_id is not None
                and content_score > 0.08
                and self.content is not None
            ):
                similar = self.content.most_similar_liked_place(
                    place.pk, user_id, self.interactions
                )
                if similar and similar[1] > 0.08:
                    reasons.append(f"Similaire à {similar[0]} que vous avez aimé")
            if place.category_id in preference_category_ids:
                reasons.append("Dans une de vos catégories préférées")
            if distance is not None:
                reasons.append(f"À {distance:.1f} km de votre zone")
            if average is not None and average >= 4 and review_count:
                reasons.append(f"Très bien noté ({average:.1f}/5)")
            if not reasons:
                reasons.append("Apprécié par la communauté")
        return {
            "place_id": int(place.pk),
            "score": round(float(score), 4),
            "reasons": reasons,
            "name": place.name,
            "category": place.category.name,
            "rating": round(average, 1) if average is not None else None,
            "review_count": review_count,
            "distance_km": round(distance, 1) if distance is not None else None,
            "latitude": place.latitude,
            "longitude": place.longitude,
            "url": f"/places/{place.pk}/booking/",
        }
