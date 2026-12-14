from django.contrib import admin
from .models import RecommendationClick, RecommendationImpression, UserPreference


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "home_latitude", "home_longitude", "is_synthetic")
    list_filter = ("is_synthetic", "favorite_categories")
    search_fields = ("user__username", "user__email")


@admin.register(RecommendationImpression)
class RecommendationImpressionAdmin(admin.ModelAdmin):
    list_display = ("place", "user", "position", "created_at")
    list_filter = ("created_at", "position")
    search_fields = ("place__name", "user__username")


@admin.register(RecommendationClick)
class RecommendationClickAdmin(admin.ModelAdmin):
    change_list_template = "admin/recommendations/recommendationclick/change_list.html"
    list_display = ("place", "user", "position", "created_at")
    list_filter = ("created_at", "position")
    search_fields = ("place__name", "user__username")

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        clicks = RecommendationClick.objects.count()
        impressions = RecommendationImpression.objects.count()
        extra_context.update(
            recommendation_ctr=round(clicks / impressions * 100, 2)
            if impressions
            else 0,
            recommendation_clicks=clicks,
            recommendation_impressions=impressions,
        )
        return super().changelist_view(request, extra_context=extra_context)
