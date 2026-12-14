import math
from collections.abc import Iterable
from typing import Any

import pandas as pd
from django.db.models import Avg, Count

from booking.models import Booking
from places.models import Place
from reviews.models import Review


INTERACTION_COLUMNS = [
    "user_id",
    "place_id",
    "rating",
    "booking_count",
    "implicit_score",
    "interaction_score",
    "timestamp",
]


def build_interaction_frame(
    reviews: Iterable[dict[str, Any]] | None = None,
    bookings: Iterable[dict[str, Any]] | None = None,
) -> pd.DataFrame:
    """Combine review ratings and confirmed bookings into sparse user-place rows."""
    if reviews is None:
        reviews = Review.objects.values("user_id", "place_id", "rating", "created_at")
    if bookings is None:
        bookings = Booking.objects.filter(status=Booking.Status.CONFIRMED).values(
            "user_id", "place_id", "start"
        )

    review_frame = pd.DataFrame.from_records(reviews)
    if review_frame.empty:
        review_frame = pd.DataFrame(
            columns=["user_id", "place_id", "rating", "review_timestamp"]
        )
    else:
        review_frame = (
            review_frame.rename(
                columns={"created_at": "review_timestamp", "timestamp": "review_timestamp"}
            )
            .groupby(["user_id", "place_id"], as_index=False)
            .agg(rating=("rating", "mean"), review_timestamp=("review_timestamp", "max"))
        )

    booking_frame = pd.DataFrame.from_records(bookings)
    if booking_frame.empty:
        booking_frame = pd.DataFrame(
            columns=["user_id", "place_id", "booking_count", "booking_timestamp"]
        )
    else:
        booking_frame = (
            booking_frame.rename(
                columns={"start": "booking_timestamp", "created_at": "booking_timestamp"}
            )
            .groupby(["user_id", "place_id"], as_index=False)
            .agg(
                booking_count=("user_id", "size"),
                booking_timestamp=("booking_timestamp", "max"),
            )
        )

    interactions = review_frame.merge(
        booking_frame, on=["user_id", "place_id"], how="outer"
    )
    if interactions.empty:
        return pd.DataFrame(columns=INTERACTION_COLUMNS)

    interactions["booking_count"] = interactions["booking_count"].fillna(0).astype(int)
    interactions["implicit_score"] = interactions["booking_count"].map(
        lambda count: min(1.0, math.log1p(count) / math.log(4))
    )
    explicit = interactions["rating"].fillna(3.5)
    interactions["interaction_score"] = (
        explicit + interactions["implicit_score"] * 0.75
    ).clip(1.0, 5.0)
    interactions["timestamp"] = interactions[
        ["review_timestamp", "booking_timestamp"]
    ].max(axis=1)
    return interactions[INTERACTION_COLUMNS].sort_values(
        ["timestamp", "user_id", "place_id"], na_position="last"
    ).reset_index(drop=True)


def load_places() -> list[Place]:
    return list(
        Place.objects.select_related("category").annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews"),
        )
    )
