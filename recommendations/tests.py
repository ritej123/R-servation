import pandas as pd
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from unittest.mock import patch

from places.models import Category, Place
from places.views import haversine_km
from recommendations.engine.hybrid import HybridRecommender
from recommendations.engine.data import build_interaction_frame
from recommendations.engine.evaluation import temporal_holdout
from recommendations.engine.metrics import (
    average_precision_at_k,
    catalog_coverage,
    diversity_at_k,
    ndcg_at_k,
    precision_at_k,
    rating_errors,
    recall_at_k,
)
from recommendations.models import (
    RecommendationClick,
    RecommendationImpression,
    UserPreference,
)


class RecommendationMetricTests(SimpleTestCase):
    def test_temporal_holdout_keeps_single_interaction_users_for_cold_start(self):
        interactions = pd.DataFrame(
            [
                {
                    "user_id": 7,
                    "place_id": 12,
                    "rating": 5,
                    "booking_count": 0,
                    "implicit_score": 0,
                    "interaction_score": 5,
                    "timestamp": pd.Timestamp("2026-01-01"),
                }
            ]
        )

        train, validation, _ = temporal_holdout(interactions)

        self.assertTrue(train.empty)
        self.assertEqual(len(validation), 1)
        self.assertEqual(validation.iloc[0]["user_id"], 7)

    def test_ranking_metrics_on_small_catalog(self):
        recommended = [4, 2, 8]
        relevant = {2, 8}

        self.assertAlmostEqual(precision_at_k(recommended, relevant, 3), 2 / 3)
        self.assertEqual(recall_at_k(recommended, relevant, 2), 0.5)
        self.assertAlmostEqual(ndcg_at_k(recommended, relevant, 3), 0.6934, places=4)
        self.assertAlmostEqual(
            average_precision_at_k(recommended, relevant, 3), 7 / 12
        )
        self.assertEqual(catalog_coverage([[4, 2], [8]], 4), 0.75)
        self.assertEqual(diversity_at_k([1, 2], {1: 1, 2: 2}), 1.0)

    def test_rating_errors_accept_numpy_arrays(self):
        errors = rating_errors(pd.Series([4.0, 3.0]).to_numpy(), [3.0, 3.0])

        self.assertAlmostEqual(errors["rmse"], 2**-0.5)
        self.assertEqual(errors["mae"], 0.5)

    def test_haversine_distance_is_in_kilometres(self):
        self.assertAlmostEqual(haversine_km(0, 0, 0, 1), 111.2, delta=0.2)


class RecommendationApiTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username="recommendation-owner", password="test-password"
        )
        self.category = Category.objects.create(name="Sport")
        self.place = Place.objects.create(
            owner=self.owner,
            category=self.category,
            name="Studio Atlas",
            address="10 rue du Lac",
            city="Tunis",
            latitude=36.8,
            longitude=10.2,
        )
        self.result = {
            "place_id": self.place.pk,
            "score": 0.82,
            "reasons": ["Très bien noté"],
            "name": self.place.name,
            "category": self.category.name,
            "rating": 4.5,
            "review_count": 2,
            "distance_km": 1.2,
            "latitude": self.place.latitude,
            "longitude": self.place.longitude,
            "url": reverse("place-booking", args=[self.place.pk]),
        }

    @patch("recommendations.views.get_recommender")
    def test_recommendation_api_shape_and_impressions(self, get_recommender):
        get_recommender.return_value.recommend.return_value = [self.result]

        response = self.client.get(reverse("recommendations-api"), {"lat": 36.8, "lng": 10.2})

        self.assertEqual(response.status_code, 200)
        recommendation = response.json()["results"][0]
        self.assertEqual(recommendation["place_id"], self.place.pk)
        self.assertIn("score", recommendation)
        self.assertIn("reasons", recommendation)
        self.assertEqual(RecommendationImpression.objects.count(), 1)

    def test_recommendation_api_rejects_invalid_coordinates(self):
        response = self.client.get(reverse("recommendations-api"), {"lat": "nan", "lng": 10})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(RecommendationImpression.objects.count(), 0)

    @patch("recommendations.views.get_recommender")
    def test_similar_api_returns_recommendation_shape(self, get_recommender):
        get_recommender.return_value.recommend_similar.return_value = [self.result]

        response = self.client.get(
            reverse("recommendations-similar-api", args=[self.place.pk])
        )

        self.assertEqual(response.status_code, 200)
        result = response.json()["results"][0]
        self.assertEqual(result["place_id"], self.place.pk)
        self.assertIn("reasons", result)

    def test_click_api_records_click_and_rejects_invalid_position(self):
        response = self.client.post(
            reverse("recommendation-click-api"),
            data={"place_id": self.place.pk, "position": 1},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(RecommendationClick.objects.get().place, self.place)

        invalid_response = self.client.post(
            reverse("recommendation-click-api"),
            data={"place_id": self.place.pk, "position": 51},
            content_type="application/json",
        )
        self.assertEqual(invalid_response.status_code, 400)

    def test_discovery_and_detail_render_recommendation_widgets(self):
        discovery = self.client.get(reverse("place-list"))
        detail = self.client.get(reverse("place-detail", args=[self.place.pk]))

        self.assertContains(discovery, "Recommandé pour vous")
        self.assertContains(detail, "Lieux similaires")
        self.assertContains(detail, reverse("recommendations-similar-api", args=[self.place.pk]))


class ColdStartTests(TestCase):
    def test_new_user_uses_preferred_category_content(self):
        user = get_user_model().objects.create_user(
            username="new-recommendation-user", password="test-password"
        )
        owner = get_user_model().objects.create_user(
            username="cold-start-owner", password="test-password"
        )
        preferred = Category.objects.create(name="Escalade")
        other = Category.objects.create(name="Coiffure")
        preferred_place = Place.objects.create(
            owner=owner,
            category=preferred,
            name="Mur Vertical",
            address="1 avenue",
            city="Tunis",
            latitude=36.8,
            longitude=10.2,
        )
        other_place = Place.objects.create(
            owner=owner,
            category=other,
            name="Studio Miroir",
            address="2 avenue",
            city="Tunis",
            latitude=36.8,
            longitude=10.2,
        )
        preference = UserPreference.objects.create(
            user=user,
            home_latitude=36.8,
            home_longitude=10.2,
        )
        preference.favorite_categories.add(preferred)
        places = [
            place
            for place in Place.objects.select_related("category")
            .annotate(
                avg_rating=Avg("reviews__rating"),
                review_count=Count("reviews"),
            )
            .order_by("pk")
        ]
        interactions = pd.DataFrame(
            columns=[
                "user_id",
                "place_id",
                "rating",
                "booking_count",
                "implicit_score",
                "interaction_score",
                "timestamp",
            ]
        )
        recommender = HybridRecommender(
            interactions,
            places,
            weights={"alpha": 0.0, "beta": 1.0, "gamma": 0.0, "delta": 0.0},
            min_interactions=5,
        )

        with patch(
            "recommendations.engine.hybrid.load_places", return_value=places
        ), patch(
            "recommendations.engine.hybrid.available_place_ids",
            return_value={preferred_place.pk, other_place.pk},
        ):
            recommendations = recommender.recommend(user_id=user.pk, k=2)

        self.assertEqual(recommendations[0]["place_id"], preferred_place.pk)


class SyntheticSeedTests(TestCase):
    def test_seed_creates_expected_sparse_preference_data(self):
        call_command("seed_recommendation_data", verbosity=0)

        preferences = UserPreference.objects.filter(is_synthetic=True)
        user_ids = list(preferences.values_list("user_id", flat=True))
        self.assertEqual(len(user_ids), 200)
        self.assertEqual(Place.objects.filter(owner_id__in=user_ids).count(), 60)
        self.assertTrue(
            all(
                count in (1, 2)
                for count in preferences.annotate(
                    category_count=Count("favorite_categories")
                ).values_list("category_count", flat=True)
            )
        )

        interactions = build_interaction_frame()
        per_user = interactions.groupby("user_id").size()
        self.assertEqual(len(per_user), 200)
        self.assertGreaterEqual(per_user.min(), 3)
        self.assertLessEqual(per_user.max(), 25)

        with self.assertRaises(CommandError):
            call_command("seed_recommendation_data", verbosity=0)
