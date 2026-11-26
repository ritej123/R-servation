from django.urls import path
from . import views

urlpatterns = [
    path("", views.PlaceListView.as_view(), name="place-list"),
    path("places/<int:pk>/", views.PlaceDetailView.as_view(), name="place-detail"),
    path("accounts/signup/", views.SignUpView.as_view(), name="signup"),
]