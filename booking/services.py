from collections.abc import Iterator
from datetime import date, datetime, timedelta

from places.models import Place


def generate_slots(
    place: Place, day_from: date, day_to: date
) -> Iterator[tuple[datetime, datetime]]:
    """Generate daily booking slots in the half-open date interval [from, to)."""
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
