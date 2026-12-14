from django.urls import path

from . import views

urlpatterns = [
    path("api/", views.recommendation_api, name="recommendations-api"),
    path(
        "api/similar/<int:place_id>/",
        views.similar_places_api,
        name="recommendations-similar-api",
    ),
    path(
        "api/click/",
        views.recommendation_click_api,
        name="recommendation-click-api",
    ),
]
