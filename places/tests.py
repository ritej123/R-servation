from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Place


class PlaceDiscoveryViewTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username="place-owner", password="test-password"
        )
        self.first_category = Category.objects.create(name="Sport")
        self.second_category = Category.objects.create(name="Loisir")
        self.place = Place.objects.create(
            owner=self.owner,
            category=self.first_category,
            name="Studio Atlas",
            address="10 rue du Lac",
            city="Tunis",
            latitude=36.8,
            longitude=10.2,
        )
        Place.objects.create(
            owner=self.owner,
            category=self.second_category,
            name="Jardin Bleu",
            address="2 avenue du Parc",
            city="Sousse",
            latitude=35.8,
            longitude=10.6,
        )

    def test_search_parameters_do_not_pre_filter_instant_results(self):
        response = self.client.get(
            reverse("place-list"),
            {"q": "Atlas", "category": self.first_category.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Studio Atlas")
        self.assertContains(response, "Jardin Bleu")
        self.assertEqual(len(response.context["places"]), 2)

    def test_place_detail_renders_shared_booking_and_favorites_controls(self):
        response = self.client.get(reverse("place-detail", args=[self.place.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "share-place")
        self.assertContains(response, "data-place-favorite")
        self.assertContains(response, reverse("place-booking", args=[self.place.pk]))
        self.assertNotContains(response, 'id="calendar"')
        self.assertNotContains(response, 'id="review-list"')

    def test_booking_and_reviews_have_separate_pages(self):
        booking_response = self.client.get(
            reverse("place-booking", args=[self.place.pk])
        )
        reviews_response = self.client.get(
            reverse("place-reviews", args=[self.place.pk])
        )

        self.assertContains(booking_response, 'id="calendar"')
        self.assertNotContains(booking_response, 'id="review-list"')
        self.assertContains(reviews_response, 'id="review-list"')
        self.assertNotContains(reviews_response, 'id="calendar"')

    def test_authentication_pages_render_the_shared_design(self):
        for url_name in ("login", "signup"):
            with self.subTest(page=url_name):
                response = self.client.get(reverse(url_name))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "auth-layout")
