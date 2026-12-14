import json
import math

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from places.models import Place

from .models import RecommendationClick, RecommendationImpression
from .services import get_recommender


def _location(request):
    raw_lat = request.GET.get("lat")
    raw_lng = request.GET.get("lng")
    if (raw_lat is None) != (raw_lng is None):
        return None, None, JsonResponse(
            {"error": "Les paramètres lat et lng doivent être fournis ensemble."},
            status=400,
        )
    if raw_lat is None:
        return None, None, None
    try:
        lat = float(raw_lat)
        lng = float(raw_lng)
    except ValueError:
        return None, None, JsonResponse(
            {"error": "Les coordonnées doivent être numériques."}, status=400
        )
    if (
        not math.isfinite(lat)
        or not math.isfinite(lng)
        or not -90 <= lat <= 90
        or not -180 <= lng <= 180
    ):
        return None, None, JsonResponse(
            {"error": "Les coordonnées sont hors limites."}, status=400
        )
    return lat, lng, None


def _requested_count(request, default=10):
    try:
        count = int(request.GET.get("k", default))
    except (TypeError, ValueError):
        return None
    return count if 1 <= count <= 50 else None


def _record_impressions(request, results):
    user = request.user if request.user.is_authenticated else None
    RecommendationImpression.objects.bulk_create(
        [
            RecommendationImpression(
                user=user,
                place_id=result["place_id"],
                position=position,
            )
            for position, result in enumerate(results, start=1)
        ],
        batch_size=100,
    )


@require_GET
def recommendation_api(request):
    lat, lng, error = _location(request)
    if error:
        return error
    count = _requested_count(request)
    if count is None:
        return JsonResponse({"error": "k doit être compris entre 1 et 50."}, status=400)
    user_id = request.user.pk if request.user.is_authenticated else None
    results = get_recommender().recommend(
        user_id=user_id,
        lat=lat,
        lng=lng,
        k=count,
    )
    _record_impressions(request, results)
    return JsonResponse({"results": results})


@require_GET
def similar_places_api(request, place_id):
    if not Place.objects.filter(pk=place_id).exists():
        return JsonResponse({"error": "Lieu introuvable."}, status=404)
    lat, lng, error = _location(request)
    if error:
        return error
    count = _requested_count(request, default=4)
    if count is None:
        return JsonResponse({"error": "k doit être compris entre 1 et 50."}, status=400)
    results = get_recommender().recommend_similar(
        place_id,
        k=count,
        lat=lat,
        lng=lng,
    )
    _record_impressions(request, results)
    return JsonResponse({"results": results})


@require_POST
def recommendation_click_api(request):
    try:
        payload = json.loads(request.body)
        place_id = int(payload["place_id"])
        position = int(payload["position"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Données de clic invalides."}, status=400)
    if not 1 <= position <= 50:
        return JsonResponse(
            {"error": "La position doit être comprise entre 1 et 50."}, status=400
        )
    place = Place.objects.filter(pk=place_id).first()
    if place is None:
        return JsonResponse({"error": "Lieu introuvable."}, status=404)
    user = request.user if request.user.is_authenticated else None
    RecommendationClick.objects.create(
        user=user,
        place=place,
        position=position,
    )
    return JsonResponse({"ok": True}, status=201)
