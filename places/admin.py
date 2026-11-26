from django.contrib import admin
from .models import Category, Place

admin.site.register(Category)

@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "category", "owner")
    list_filter = ("category", "city")
    search_fields = ("name", "address", "city")
