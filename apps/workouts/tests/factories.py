from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from apps.workouts.models import Exercise, Workout


def make_workout(user, *, performed_at=None, workout_type="strength", minutes=60, exercises=()):
    """Create a workout with exercises given as (name, sets, reps, weight_kg) tuples."""
    workout = Workout.objects.create(
        user=user,
        workout_type=workout_type,
        performed_at=performed_at or timezone.now(),
        duration_minutes=minutes,
    )
    Exercise.objects.bulk_create(
        Exercise(
            workout=workout,
            name=name,
            order=index,
            sets=sets,
            reps=reps,
            weight_kg=None if weight is None else Decimal(str(weight)),
        )
        for index, (name, sets, reps, weight) in enumerate(exercises)
    )
    return workout


def at(value: str) -> datetime:
    return timezone.make_aware(datetime.fromisoformat(value))
