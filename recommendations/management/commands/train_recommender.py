from datetime import datetime, timezone as datetime_timezone
from pathlib import Path

import joblib
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.cache import cache

from places.models import Place
from recommendations.engine.data import build_interaction_frame, load_places
from recommendations.engine.hybrid import HybridRecommender
from recommendations.services import CACHE_KEY


class Command(BaseCommand):
    help = "Entraîne le moteur hybride et sauvegarde ses artefacts locaux."

    def handle(self, *args, **options):
        interactions = build_interaction_frame()
        places = load_places()
        recommender = HybridRecommender(interactions, places)
        artifact_path = Path(settings.RECOMMENDATION_ARTIFACT_PATH)
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        metadata = {
            "trained_at": datetime.now(datetime_timezone.utc).isoformat(),
            "user_count": get_user_model().objects.count(),
            "place_count": Place.objects.count(),
            "interaction_count": len(interactions),
            "weights": recommender.weights,
        }
        joblib.dump(
            {"recommender": recommender, "metadata": metadata},
            artifact_path,
            compress=3,
        )
        cache.delete(CACHE_KEY)
        self.stdout.write(
            self.style.SUCCESS(
                f"Moteur entraîné ({metadata['interaction_count']} interactions) : "
                f"{artifact_path}"
            )
        )
