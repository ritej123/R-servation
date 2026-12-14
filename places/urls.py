from django.urls import path
from . import views

urlpatterns = [
    path("", views.PlaceListView.as_view(), name="place-list"),
    path("places/<int:pk>/booking/", views.PlaceBookingView.as_view(), name="place-booking"),
    path("places/<int:pk>/reviews/", views.PlaceReviewsView.as_view(), name="place-reviews"),
    path("places/<int:pk>/", views.PlaceDetailView.as_view(), name="place-detail"),
    path("accounts/signup/", views.SignUpView.as_view(), name="signup"),
]