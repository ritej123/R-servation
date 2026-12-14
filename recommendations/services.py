from pathlib import Path

import joblib
from django.conf import settings
from django.core.cache import cache

from places.models import Place

from .engine.data import build_interaction_frame, load_places
from .engine.hybrid import HybridRecommender


CACHE_KEY = "recommendations.hybrid_recommender.v1"


def build_recommender(popularity_only: bool = False) -> HybridRecommender:
    return HybridRecommender(
        interactions=build_interaction_frame(),
        places=load_places(),
        popularity_only=popularity_only,
    )


def get_recommender(force_reload: bool = False) -> HybridRecommender:
    if not force_reload:
        cached = cache.get(CACHE_KEY)
        if cached is not None:
            return cached

    artifact_path = Path(settings.RECOMMENDATION_ARTIFACT_PATH)
    if artifact_path.is_file():
        payload = joblib.load(artifact_path)
        recommender = payload["recommender"]
    else:
        recommender = build_recommender(popularity_only=True)

    cache.set(
        CACHE_KEY,
        recommender,
        timeout=getattr(settings, "RECOMMENDATION_CACHE_TIMEOUT", 300),
    )
    return recommender


def recommendation_catalog_size() -> int:
    return Place.objects.count()
