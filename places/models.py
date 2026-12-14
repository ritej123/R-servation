from django.conf import settings
from django.db import models


class Category(models.Model):
    name = models.CharField("nom", max_length=100, unique=True)

    class Meta:
        verbose_name = "catégorie"

    def __str__(self):
        return self.name


class Place(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="places"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="places"
    )
    name = models.CharField("nom", max_length=150)
    description = models.TextField(blank=True)
    tags = models.CharField("mots-clés", max_length=500, blank=True)
    address = models.CharField("adresse", max_length=255)
    city = models.CharField("ville", max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()
    image = models.ImageField(upload_to="places/", blank=True, null=True)

    # paramètres de réservation
    opening_time = models.TimeField("ouverture", default="08:00")
    closing_time = models.TimeField("fermeture", default="20:00")
    slot_duration = models.PositiveIntegerField(
        "durée d'un créneau (min)", default=60
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "lieu"
        verbose_name_plural = "lieux"

    def __str__(self):
        return f"{self.name} ({self.city})"
