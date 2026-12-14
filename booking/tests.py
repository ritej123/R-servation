from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from places.models import Category, Place

from .models import Booking


class BookingPageSyncTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="place-owner", password="test-password"
        )
        self.guest = user_model.objects.create_user(
            username="booking-guest", password="test-password"
        )
        category = Category.objects.create(name="Studio")
        place = Place.objects.create(
            owner=self.owner,
            category=category,
            name="Studio Atlas",
            address="10 rue du Lac",
            city="Tunis",
            latitude=36.8,
            longitude=10.2,
        )
        start = timezone.now() + timedelta(days=2)
        self.booking = Booking.objects.create(
            user=self.guest,
            place=place,
            start=start,
            end=start + timedelta(hours=1),
        )
        self.client.force_login(self.guest)

    def test_cancellation_publishes_cross_page_sync_message(self):
        response = self.client.post(
            reverse("my-bookings-cancel", args=[self.booking.pk]),
            follow=True,
        )

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CANCELLED)
        self.assertContains(response, "Votre réservation a été annulée.")
        self.assertContains(response, 'data-reservation-sync="true"')
