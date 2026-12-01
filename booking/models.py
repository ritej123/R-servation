from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmée"
        CANCELLED = "cancelled", "Annulée"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    place = models.ForeignKey(
        "places.Place", on_delete=models.CASCADE, related_name="bookings"
    )
    start = models.DateTimeField("début")
    end = models.DateTimeField("fin")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.CONFIRMED
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start"]
        verbose_name = "réservation"

    def __str__(self):
        return f"{self.place} - {self.start:%d/%m/%Y %H:%M}"

    def clean(self):
        if self.place_id and self.start and self.end:
            if self.end <= self.start:
                raise ValidationError("La fin doit être après le début.")
            overlap = Booking.objects.filter(
                place=self.place,
                status=self.Status.CONFIRMED,
                start__lt=self.end,
                end__gt=self.start,
            ).exclude(pk=self.pk)
            if overlap.exists():
                raise ValidationError("Ce créneau est déjà réservé.")