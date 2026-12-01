import json

from django.db.models import Avg, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from places.models import Place

from .models import Review


def place_stats(place):
    """Moyenne et nombre d'avis d'un lieu."""
    stats = place.reviews.aggregate(avg=Avg("rating"), count=Count("id"))
    return {"average": round(stats["avg"] or 0, 1), "count": stats["count"]}


@require_POST
def save_review(request, place_id):
    """UI : publie ou met à jour l'avis et renvoie les données pour rafraîchir la page."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Connectez-vous pour laisser un avis."}, status=401)
    place = get_object_or_404(Place, pk=place_id)

    try:
        data = json.loads(request.body)
        rating = int(data["rating"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Données invalides."}, status=400)

    comment = str(data.get("comment", "")).strip()
    if not 1 <= rating <= 5:
        return JsonResponse({"error": "La note doit être comprise entre 1 et 5."}, status=400)
    if len(comment) > 1000:
        return JsonResponse({"error": "Commentaire trop long (1000 caractères maximum)."}, status=400)

    review, created = Review.objects.update_or_create(
        user=request.user,
        place=place,
        defaults={"rating": rating, "comment": comment},
    )

    return JsonResponse(
        {
            "ok": True,
            "created": created,
            **place_stats(place),
            "review": {
                "userId": request.user.id,
                "username": request.user.username,
                "rating": review.rating,
                "comment": review.comment,
                "date": timezone.localtime(review.created_at).strftime("%d/%m/%Y"),
            },
        }
    )


@require_POST
def delete_review(request, place_id):
    """UI : supprime l'avis de l'utilisateur et renvoie la nouvelle moyenne."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Connectez-vous d'abord."}, status=401)
    place = get_object_or_404(Place, pk=place_id)

    # Filtre sur user : on ne peut supprimer que son propre avis
    review = get_object_or_404(Review, place=place, user=request.user)
    review.delete()

    return JsonResponse({"ok": True, **place_stats(place)})