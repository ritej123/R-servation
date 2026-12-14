import json
from datetime import date, datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from places.models import Place

from .models import Booking


def local_iso(dt):
    """Datetime avec fuseau -> chaîne ISO à l'heure locale, sans fuseau."""
    return timezone.localtime(dt).replace(tzinfo=None).isoformat()


def generate_slots(place, day_from, day_to):
    """Génère les créneaux (début, fin) entre deux dates (day_to exclu)."""
    step = timedelta(minutes=place.slot_duration)
    if step <= timedelta(0):
        return
    day = day_from
    while day < day_to:
        current = datetime.combine(day, place.opening_time)
        close = datetime.combine(day, place.closing_time)
        while current + step <= close:
            yield current, current + step
            current += step
        day += timedelta(days=1)


@require_GET
def place_events(request, place_id):
    """UI : alimente le calendrier avec les créneaux libres et réservés du lieu."""
    place = get_object_or_404(Place, pk=place_id)
    try:
        day_from = date.fromisoformat(request.GET["start"][:10])
        day_to = date.fromisoformat(request.GET["end"][:10])
    except (KeyError, ValueError):
        return JsonResponse({"error": "Paramètres invalides."}, status=400)
    if day_to <= day_from or (day_to - day_from).days > 62:
        return JsonResponse({"error": "Période invalide."}, status=400)

    range_start = timezone.make_aware(datetime.combine(day_from, time.min))
    range_end = timezone.make_aware(datetime.combine(day_to, time.min))
    now = timezone.now()

    bookings = list(
        Booking.objects.filter(
            place=place,
            status=Booking.Status.CONFIRMED,
            start__lt=range_end,
            end__gt=range_start,
        )
    )

    events = []

    # 1. Les réservations (les miennes en bleu, celles des autres en gris)
    for b in bookings:
        mine = request.user.is_authenticated and b.user_id == request.user.id
        event = {
            "title": "Ma réservation" if mine else "Réservé",
            "start": local_iso(b.start),
            "end": local_iso(b.end),
            "color": "#0d6efd" if mine else "#adb5bd",
            "extendedProps": {"type": "mine" if mine else "taken"},
        }
        if mine:
            event["extendedProps"]["bookingId"] = b.pk
        events.append(event)

    # 2. Les créneaux encore libres et dans le futur
    for slot_start, slot_end in generate_slots(place, day_from, day_to):
        s = timezone.make_aware(slot_start)
        e = timezone.make_aware(slot_end)
        if s <= now:
            continue
        if any(b.start < e and b.end > s for b in bookings):
            continue
        events.append(
            {
                "title": "Libre",
                "start": slot_start.isoformat(),
                "end": slot_end.isoformat(),
                "color": "#198754",
                "extendedProps": {"type": "available", "slot": slot_start.isoformat()},
            }
        )

    return JsonResponse(events, safe=False)


@require_POST
def book_slot(request, place_id):
    """UI : réserve le créneau choisi dans le calendrier et renvoie le résultat."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Connectez-vous pour réserver."}, status=401)
    place = get_object_or_404(Place, pk=place_id)

    try:
        start_naive = datetime.fromisoformat(json.loads(request.body)["slot"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Créneau invalide."}, status=400)

    # Le créneau demandé doit être un vrai créneau du lieu
    day = start_naive.date()
    valid_slots = dict(generate_slots(place, day, day + timedelta(days=1)))
    end_naive = valid_slots.get(start_naive)
    if end_naive is None:
        return JsonResponse({"error": "Ce créneau n'existe pas."}, status=400)

    start = timezone.make_aware(start_naive)
    end = timezone.make_aware(end_naive)
    if start <= timezone.now():
        return JsonResponse({"error": "Ce créneau est déjà passé."}, status=400)

    booking = Booking(user=request.user, place=place, start=start, end=end)
    try:
        with transaction.atomic():
            # Verrou sur le lieu : évite deux réservations simultanées du même
            # créneau (effectif sur PostgreSQL, ignoré par SQLite)
            Place.objects.select_for_update().get(pk=place.pk)
            booking.full_clean()
            booking.save()
    except ValidationError as exc:
        return JsonResponse({"error": " ".join(exc.messages)}, status=409)

    return JsonResponse({"ok": True, "id": booking.pk}, status=201)


@require_POST
def cancel_booking(request, booking_id):
    """UI : annule depuis le calendrier une réservation future de l'utilisateur."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Connectez-vous d'abord."}, status=401)

    # Filtre sur user : on ne peut annuler que ses propres réservations
    booking = get_object_or_404(Booking, pk=booking_id, user=request.user)
    if booking.start <= timezone.now():
        return JsonResponse(
            {"error": "Impossible d'annuler une réservation passée."}, status=400
        )

    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status"])
    return JsonResponse({"ok": True})


@login_required
def my_bookings(request):
    """UI : affiche les réservations à venir, l'historique et celles reçues par un propriétaire."""
    now = timezone.now()
    mine = Booking.objects.filter(user=request.user).select_related("place")

    context = {
        "upcoming": mine.filter(status=Booking.Status.CONFIRMED, start__gt=now).order_by("start"),
        # tout ce qui n'est pas « confirmée ET à venir »
        "history": mine.exclude(status=Booking.Status.CONFIRMED, start__gt=now).order_by("-start"),
        "is_owner": request.user.places.exists(),
    }
    if context["is_owner"]:
        context["received"] = (
            Booking.objects.filter(
                place__owner=request.user,
                status=Booking.Status.CONFIRMED,
                start__gt=now,
            )
            .select_related("place", "user")
            .order_by("start")
        )
    return render(request, "booking/my_bookings.html", context)


@login_required
@require_POST
def cancel_booking_page(request, booking_id):
    """UI : traite l'annulation envoyée depuis le formulaire « Mes réservations »."""
    booking = get_object_or_404(Booking, pk=booking_id, user=request.user)
    if booking.status == Booking.Status.CONFIRMED and booking.start > timezone.now():
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=["status"])
        messages.success(
            request,
            "Votre réservation a été annulée.",
            extra_tags="reservation-sync",
        )
    return redirect("my-bookings")