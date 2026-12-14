from math import asin, cos, radians, sin, sqrt

from django.contrib.auth.forms import UserCreationForm
from django.db.models import Avg, Count
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from .models import Category, Place


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance en kilomètres entre deux points GPS."""
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


class PlaceListView(ListView):
    """UI : liste, filtre les lieux et fournit leurs données pour la carte."""

    model = Place
    template_name = "places/place_list.html"
    context_object_name = "places"

    def get_queryset(self):
        # annotate : moyenne et nombre d'avis de chaque lieu (pour l'affichage)
        qs = Place.objects.select_related("category").annotate(
            avg_rating=Avg("reviews__rating"), review_count=Count("reviews")
        )

        places = list(qs)

        # Recherche géographique : on a besoin de lat, lng et d'un rayon
        try:
            lat = float(self.request.GET["lat"])
            lng = float(self.request.GET["lng"])
            radius = float(self.request.GET.get("radius", 10))
        except (KeyError, ValueError):
            return places

        for p in places:
            p.distance = haversine_km(lat, lng, p.latitude, p.longitude)
        places = [p for p in places if p.distance <= radius]
        return sorted(places, key=lambda p: p.distance)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Category.objects.all()
        ctx["radii"] = [10, 25, 50, 100]
        # données envoyées au JavaScript pour dessiner les marqueurs
        ctx["places_json"] = [
            {
                "id": p.pk,
                "name": p.name,
                "category": p.category.name,
                "lat": p.latitude,
                "lng": p.longitude,
                "url": reverse("place-detail", args=[p.pk]),
            }
            for p in ctx["places"]
        ]
        return ctx


class PlaceSectionView(DetailView):
    """Contexte commun aux pages d'un lieu."""

    model = Place
    context_object_name = "place"
    active_section = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        reviews = self.object.reviews.select_related("user")
        stats = reviews.aggregate(avg=Avg("rating"), count=Count("id"))
        ctx["average"] = round(stats["avg"] or 0, 1)
        ctx["review_count"] = stats["count"]
        ctx["active_section"] = self.active_section
        return ctx


class PlaceDetailView(PlaceSectionView):
    """UI : présente le lieu et ses informations pratiques."""

    template_name = "places/place_detail.html"
    active_section = "overview"


class PlaceBookingView(PlaceSectionView):
    """UI : affiche uniquement le calendrier de réservation du lieu."""

    template_name = "places/place_booking.html"
    active_section = "booking"


class PlaceReviewsView(PlaceSectionView):
    """UI : affiche les avis et le formulaire de notation du lieu."""

    template_name = "places/place_reviews.html"
    active_section = "reviews"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        reviews = self.object.reviews.select_related("user")
        ctx["reviews"] = reviews
        ctx["my_review"] = (
            reviews.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        return ctx


class SignUpView(CreateView):
    """UI : affiche le formulaire de création de compte puis redirige vers la connexion."""

    form_class = UserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")
