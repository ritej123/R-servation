from django.urls import path
from . import views

urlpatterns = [
    path("api/places/<int:place_id>/events/", views.place_events, name="booking-events"),
    path("api/places/<int:place_id>/book/", views.book_slot, name="booking-book"),
    path("api/bookings/<int:booking_id>/cancel/", views.cancel_booking, name="booking-cancel"),
    path("mine/", views.my_bookings, name="my-bookings"),
    path("mine/<int:booking_id>/cancel/", views.cancel_booking_page, name="my-bookings-cancel"),
]