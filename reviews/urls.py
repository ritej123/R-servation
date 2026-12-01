from django.urls import path
from . import views

urlpatterns = [
    path("api/places/<int:place_id>/review/", views.save_review, name="review-save"),
    path("api/places/<int:place_id>/review/delete/", views.delete_review, name="review-delete"),
]