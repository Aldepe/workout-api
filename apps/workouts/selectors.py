"""Read-side queries for workouts (ADR-0010).

Every aggregation runs in PostgreSQL: the amount of data sent to Python does not
grow with the number of workouts a user has.
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, QuerySet, Sum
from django.db.models.functions import Lower, TruncWeek
from django.utils import timezone

from .models import Exercise, Workout

VOLUME = ExpressionWrapper(
    F("sets") * F("reps") * F("weight_kg"),
    output_field=DecimalField(max_digits=14, decimal_places=2),
)


def workouts_for_user(
    user, *, date_from: date | None = None, date_to: date | None = None, workout_type=None
) -> QuerySet[Workout]:
    queryset = Workout.objects.filter(user=user).prefetch_related("exercises")
    if date_from:
        queryset = queryset.filter(performed_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(performed_at__date__lte=date_to)
    if workout_type:
        queryset = queryset.filter(workout_type=workout_type)
    return queryset


def weekly_stats(user, *, weeks: int) -> list[dict]:
    """Workouts, minutes and volume (sets x reps x kg) per ISO week, oldest first.

    Weeks with no activity are returned with zeros so a chart has no gaps.
    """
    today = timezone.now().date()
    current_monday = today - timedelta(days=today.weekday())
    first_monday = current_monday - timedelta(weeks=weeks - 1)
    since = timezone.make_aware(datetime.combine(first_monday, time.min))

    sessions = (
        Workout.objects.filter(user=user, performed_at__gte=since)
        .annotate(week=TruncWeek("performed_at"))
        .values("week")
        .annotate(workouts=Count("id"), minutes=Sum("duration_minutes"))
    )
    # Volume is aggregated separately: joining exercises into the query above
    # would multiply each workout's minutes by its number of exercises.
    volumes = (
        Exercise.objects.filter(
            workout__user=user, workout__performed_at__gte=since, weight_kg__isnull=False
        )
        .annotate(week=TruncWeek("workout__performed_at"))
        .values("week")
        .annotate(volume=Sum(VOLUME))
    )

    by_week = {row["week"].date(): row for row in sessions}
    volume_by_week = {row["week"].date(): row["volume"] for row in volumes}

    result = []
    for offset in range(weeks):
        monday = first_monday + timedelta(weeks=offset)
        row = by_week.get(monday, {})
        result.append(
            {
                "week_start": monday,
                "workouts": row.get("workouts", 0),
                "minutes": row.get("minutes") or 0,
                "volume_kg": volume_by_week.get(monday) or Decimal("0"),
            }
        )
    return result


def personal_records(user) -> list[dict]:
    """Heaviest set per exercise (case-insensitive) and when it was first achieved.

    Uses PostgreSQL DISTINCT ON: one query, no matter how many exercises.
    """
    rows = (
        Exercise.objects.filter(workout__user=user, weight_kg__isnull=False)
        .annotate(key=Lower("name"))
        .order_by("key", "-weight_kg", "workout__performed_at")
        .distinct("key")
        # "key" must stay in values(): DISTINCT ON needs the annotation in the SELECT.
        .values("key", "name", "weight_kg", "reps", "workout_id", "workout__performed_at")
    )
    return [
        {
            "exercise": row["name"],
            "weight_kg": row["weight_kg"],
            "reps": row["reps"],
            "workout_id": row["workout_id"],
            "achieved_at": row["workout__performed_at"],
        }
        for row in rows
    ]


def exercise_progress(user, *, exercise: str, limit: int = 200) -> list[dict]:
    """One point per workout for the given exercise, oldest first (for a chart)."""
    rows = (
        Exercise.objects.filter(workout__user=user, name__iexact=exercise.strip())
        .values("workout_id", "workout__performed_at")
        .annotate(max_weight_kg=Max("weight_kg"), total_sets=Sum("sets"), volume_kg=Sum(VOLUME))
        .order_by("-workout__performed_at")[:limit]
    )
    return [
        {
            "workout_id": row["workout_id"],
            "performed_at": row["workout__performed_at"],
            "max_weight_kg": row["max_weight_kg"],
            "total_sets": row["total_sets"],
            "volume_kg": row["volume_kg"] or Decimal("0"),
        }
        for row in reversed(rows)
    ]
