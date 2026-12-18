from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower


class Workout(models.Model):
    """A training session. Groups exercises and owns session-level data (ADR-0004)."""

    class Type(models.TextChoices):
        STRENGTH = "strength", "Fuerza"
        CARDIO = "cardio", "Cardio"
        HIIT = "hiit", "HIIT"
        MOBILITY = "mobility", "Movilidad"
        OTHER = "other", "Otro"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workouts"
    )
    workout_type = models.CharField(max_length=20, choices=Type.choices)
    performed_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    notes = models.TextField(blank=True)
    # Idempotency (ADR-0002 / ADR-0012): the DB is the last line of defence.
    idempotency_key = models.UUIDField(null=True, blank=True, editable=False)
    idempotency_fingerprint = models.CharField(max_length=64, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            # Serves the history list, date-range filters and weekly stats (ADR-0010).
            models.Index(fields=["user", "-performed_at"], name="workout_user_performed_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="workout_unique_idempotency_key_per_user",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_workout_type_display()} · {self.performed_at:%Y-%m-%d}"


class Exercise(models.Model):
    """One exercise within a workout, with its own load data (ADR-0004)."""

    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name="exercises")
    name = models.CharField(max_length=100)
    order = models.PositiveSmallIntegerField(default=0)
    sets = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    reps = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    weight_kg = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )

    class Meta:
        ordering = ("order", "id")
        indexes = [
            # Case-insensitive lookups for records and progress (ADR-0010).
            models.Index(Lower("name"), name="exercise_name_lower_idx"),
        ]

    def __str__(self) -> str:
        return self.name
