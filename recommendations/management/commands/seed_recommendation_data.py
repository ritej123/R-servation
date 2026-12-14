import random
from datetime import date, timedelta
from math import asin, cos, radians, sin, sqrt

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from faker import Faker

from booking.models import Booking
from booking.services import generate_slots
from places.models import Category, Place

from recommendations.models import UserPreference


SEED = 20261214
USER_COUNT = 200
PLACE_COUNT = 60
CATEGORY_NAMES = [
    "Salle de sport",
    "Salon de coiffure",
    "Terrain de sport",
    "Cabinet médical",
    "Coworking",
    "Espace bien-être",
    "Studio de danse",
    "Salle événementielle",
]
CATEGORY_CONTENT = {
    "Salle de sport": (
        ["fitness", "musculation", "cardio", "crossfit"],
        "Un espace lumineux avec des équipements modernes pour votre entraînement.",
    ),
    "Salon de coiffure": (
        ["coiffure", "beauté", "soins", "style"],
        "Une équipe attentive vous accueille pour une expérience beauté personnalisée.",
    ),
    "Terrain de sport": (
        ["football", "sport", "plein air", "équipe"],
        "Un terrain entretenu, idéal pour jouer et se retrouver en équipe.",
    ),
    "Cabinet médical": (
        ["santé", "consultation", "soins", "bien-être"],
        "Un cabinet accueillant pour des consultations et des soins de proximité.",
    ),
    "Coworking": (
        ["travail", "wifi", "réunion", "calme"],
        "Un espace de travail partagé avec wifi rapide et salles de réunion.",
    ),
    "Espace bien-être": (
        ["massage", "détente", "yoga", "relaxation"],
        "Un espace calme dédié à la détente, au yoga et à la récupération.",
    ),
    "Studio de danse": (
        ["danse", "musique", "cours", "mouvement"],
        "Un studio avec parquet et sonorisation pour cours et répétitions.",
    ),
    "Salle événementielle": (
        ["événement", "fête", "réception", "célébration"],
        "Une salle modulable pour organiser vos rencontres et célébrations.",
    ),
}
DISTRICTS = [
    ("Tunis", 36.8065, 10.1815),
    ("Ariana", 36.8625, 10.1956),
    ("La Marsa", 36.8782, 10.3247),
    ("Ben Arous", 36.7545, 10.2217),
    ("Le Bardo", 36.8092, 10.1406),
    ("Manouba", 36.8080, 10.0972),
    ("Radès", 36.7681, 10.2758),
]


def distance_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    haversine = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 6371 * 2 * asin(sqrt(haversine))


class Command(BaseCommand):
    help = "Génère un jeu de données déterministe pour tester les recommandations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Supprime les utilisateurs et lieux synthétiques avant la génération.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        preference_model = UserPreference
        synthetic_user_ids = list(
            preference_model.objects.filter(is_synthetic=True).values_list(
                "user_id", flat=True
            )
        )
        if synthetic_user_ids and not options["reset"]:
            raise CommandError(
                "Des données synthétiques existent déjà. Relancez avec --reset."
            )
        if options["reset"] and synthetic_user_ids:
            get_user_model().objects.filter(pk__in=synthetic_user_ids).delete()

        rng = random.Random(SEED)
        fake = Faker("fr_FR")
        fake.seed_instance(SEED)
        Faker.seed(SEED)
        categories = {
            category.name: category
            for category in (
                Category.objects.get_or_create(name=name)[0]
                for name in CATEGORY_NAMES
            )
        }

        users = self._create_users(fake)
        preferences = self._create_preferences(users, categories, rng)
        places = self._create_places(users, categories, fake, rng)
        reviews, bookings = self._create_interactions(
            users, preferences, places, rng
        )
        from reviews.models import Review

        Review.objects.bulk_create(reviews, batch_size=500)
        Booking.objects.bulk_create(bookings, batch_size=500)

        self.stdout.write(
            self.style.SUCCESS(
                f"Généré : {len(users)} utilisateurs, {len(places)} lieux, "
                f"{len(reviews)} avis, {len(bookings)} réservations "
                f"(graine {SEED})."
            )
        )

    def _create_users(self, fake):
        user_model = get_user_model()
        users = []
        for index in range(1, USER_COUNT + 1):
            user = user_model(
                username=f"reco_demo_{index:03d}",
                email=f"reco_demo_{index:03d}@example.test",
                first_name=fake.first_name(),
                last_name=fake.last_name(),
            )
            user.set_unusable_password()
            users.append(user)
        return user_model.objects.bulk_create(users, batch_size=500)

    def _create_preferences(self, users, categories, rng):
        category_list = list(categories.values())
        preference_objects = [
            UserPreference(
                user=user,
                home_latitude=36.8065 + rng.uniform(-0.09, 0.09),
                home_longitude=10.1815 + rng.uniform(-0.13, 0.13),
                is_synthetic=True,
            )
            for user in users
        ]
        preferences = UserPreference.objects.bulk_create(
            preference_objects, batch_size=500
        )
        through = UserPreference.favorite_categories.through
        preference_categories = []
        for preference in preferences:
            favorite_count = rng.randint(1, 2)
            for category in rng.sample(category_list, favorite_count):
                preference_categories.append(
                    through(
                        userpreference_id=preference.pk,
                        category_id=category.pk,
                    )
                )
        through.objects.bulk_create(preference_categories, batch_size=500)
        for preference in preferences:
            preference._pref_category_ids = [
                row.category_id
                for row in preference_categories
                if row.userpreference_id == preference.pk
            ]
        return preferences

    def _create_places(self, users, categories, fake, rng):
        names = {
            "Salle de sport": ["Pulse Gym", "Urban Fitness", "Atlas Training"],
            "Salon de coiffure": ["Studio Élégance", "Miroir", "Belle Allure"],
            "Terrain de sport": ["Arena", "Terrain Horizon", "City Sports"],
            "Cabinet médical": ["Cabinet Santé", "Centre Médical", "Clinique Jasmin"],
            "Coworking": ["Le Hub", "WorkLab", "Station Créative"],
            "Espace bien-être": ["Oasis Zen", "Source", "Espace Sérénité"],
            "Studio de danse": ["Studio Tempo", "Mouvement", "Danse Lab"],
            "Salle événementielle": ["La Verrière", "Espace Célébration", "Le Patio"],
        }
        place_objects = []
        for index in range(1, PLACE_COUNT + 1):
            category_name = CATEGORY_NAMES[(index - 1) % len(CATEGORY_NAMES)]
            tags, description = CATEGORY_CONTENT[category_name]
            city, center_lat, center_lng = rng.choice(DISTRICTS)
            place_objects.append(
                Place(
                    owner=users[(index - 1) % len(users)],
                    category=categories[category_name],
                    name=f"{rng.choice(names[category_name])} {index:02d}",
                    description=f"{description} {fake.sentence(nb_words=8)}",
                    tags=", ".join(rng.sample(tags, min(3, len(tags)))),
                    address=fake.street_address(),
                    city=city,
                    latitude=center_lat + rng.uniform(-0.012, 0.012),
                    longitude=center_lng + rng.uniform(-0.016, 0.016),
                    opening_time=fake.time_object().replace(
                        hour=rng.randint(7, 9), minute=0, second=0, microsecond=0
                    ),
                    closing_time=None,
                    slot_duration=60,
                )
            )
        for place in place_objects:
            place.closing_time = place.opening_time.replace(
                hour=min(place.opening_time.hour + 10, 23)
            )
        return Place.objects.bulk_create(place_objects, batch_size=500)

    def _create_interactions(self, users, preferences, places, rng):
        from reviews.models import Review

        reviews = []
        bookings = []
        reserved_slots = {place.pk: set() for place in places}
        current_date = timezone.localdate()
        for user, preference in zip(users, preferences):
            favorite_categories = set(preference._pref_category_ids)
            user_places = rng.sample(places, rng.randint(3, 25))
            for place in user_places:
                preferred = place.category_id in favorite_categories
                distance = distance_km(
                    preference.home_latitude,
                    preference.home_longitude,
                    place.latitude,
                    place.longitude,
                )
                rating_mean = 2.5 + (1.45 if preferred else 0) + max(
                    0, 0.55 - distance / 25
                )
                rating = max(
                    1,
                    min(5, round(rng.gauss(rating_mean, 0.85))),
                )
                create_review = rng.random() < 0.72
                create_booking = rng.random() < (0.25 + 0.30 * preferred)
                if not create_review and not create_booking:
                    create_review = True
                status = (
                    Booking.Status.CANCELLED
                    if create_booking and rng.random() < 0.08
                    else Booking.Status.CONFIRMED
                )
                if create_booking and status == Booking.Status.CANCELLED:
                    create_review = True
                if create_review:
                    reviews.append(
                        Review(
                            user=user,
                            place=place,
                            rating=rating,
                            comment="Lieu agréable, je recommande."
                            if rating >= 4 and rng.random() < 0.35
                            else "",
                        )
                    )
                if create_booking:
                    slot = self._available_seed_slot(
                        place,
                        current_date,
                        reserved_slots[place.pk],
                        rng,
                    )
                    if slot is not None:
                        start_naive, end_naive = slot
                        bookings.append(
                            Booking(
                                user=user,
                                place=place,
                                start=timezone.make_aware(start_naive),
                                end=timezone.make_aware(end_naive),
                                status=status,
                            )
                        )
            if not any(review.user_id == user.pk for review in reviews):
                place = user_places[0]
                reviews.append(
                    Review(
                        user=user,
                        place=place,
                        rating=4,
                        comment="Très bonne expérience.",
                    )
                )

        return reviews, bookings

    def _available_seed_slot(self, place, current_date, reserved, rng):
        candidates = []
        for offset in range(-60, 181):
            day = current_date + timedelta(days=offset)
            candidates.extend(generate_slots(place, day, day + timedelta(days=1)))
        rng.shuffle(candidates)
        for start, end in candidates:
            key = (start.date(), start.time())
            if key not in reserved:
                reserved.add(key)
                return start, end
        return None
