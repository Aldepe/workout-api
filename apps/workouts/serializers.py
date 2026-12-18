from django.db import transaction
from rest_framework import serializers

from .models import Exercise, Workout


class ExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exercise
        fields = ("id", "name", "order", "sets", "reps", "weight_kg")
        read_only_fields = ("id",)

    def validate_name(self, value: str) -> str:
        # Collapse whitespace so "Press  banca " and "Press banca" group together (ADR-0010).
        return " ".join(value.split())


class WorkoutSerializer(serializers.ModelSerializer):
    """Workout with its exercises, written in a single atomic operation (ADR-0009)."""

    exercises = ExerciseSerializer(many=True)

    class Meta:
        model = Workout
        fields = (
            "id",
            "workout_type",
            "performed_at",
            "duration_minutes",
            "notes",
            "exercises",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_exercises(self, value: list[dict]) -> list[dict]:
        if len(value) > 50:
            raise serializers.ValidationError("Un entreno admite como máximo 50 ejercicios.")
        return value

    @transaction.atomic
    def create(self, validated_data: dict) -> Workout:
        exercises = validated_data.pop("exercises")
        workout = Workout.objects.create(**validated_data)
        self._bulk_create_exercises(workout, exercises)
        return workout

    @transaction.atomic
    def update(self, instance: Workout, validated_data: dict) -> Workout:
        exercises = validated_data.pop("exercises", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if exercises is not None:
            # The exercise list is replaced as a whole: simple, predictable semantics.
            instance.exercises.all().delete()
            self._bulk_create_exercises(instance, exercises)
        return instance

    @staticmethod
    def _bulk_create_exercises(workout: Workout, exercises: list[dict]) -> None:
        Exercise.objects.bulk_create(
            Exercise(workout=workout, **{"order": index, **data})
            for index, data in enumerate(exercises)
        )
        # Drop any prefetched list so the response reflects what was just written.
        if hasattr(workout, "_prefetched_objects_cache"):
            workout._prefetched_objects_cache.pop("exercises", None)


class WorkoutFilterSerializer(serializers.Serializer):
    """Validates the list query params (?from=&to=&type=) instead of trusting raw strings."""

    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    type = serializers.ChoiceField(choices=Workout.Type.choices, required=False)

    @classmethod
    def from_query_params(cls, params) -> "WorkoutFilterSerializer":
        raw = {
            "date_from": params.get("from"),
            "date_to": params.get("to"),
            "type": params.get("type"),
        }
        return cls(data={key: value for key, value in raw.items() if value})

    def validate(self, attrs: dict) -> dict:
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if start and end and start > end:
            raise serializers.ValidationError("'from' debe ser anterior o igual a 'to'.")
        return attrs


class WeeklyStatSerializer(serializers.Serializer):
    """Output contract of /stats/weekly/ (decimals as strings, ADR-0011)."""

    week_start = serializers.DateField()
    workouts = serializers.IntegerField()
    minutes = serializers.IntegerField()
    volume_kg = serializers.DecimalField(max_digits=14, decimal_places=2)


class RecordSerializer(serializers.Serializer):
    exercise = serializers.CharField()
    weight_kg = serializers.DecimalField(max_digits=6, decimal_places=2)
    reps = serializers.IntegerField()
    workout_id = serializers.IntegerField()
    achieved_at = serializers.DateTimeField()


class ProgressPointSerializer(serializers.Serializer):
    workout_id = serializers.IntegerField()
    performed_at = serializers.DateTimeField()
    max_weight_kg = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    total_sets = serializers.IntegerField()
    volume_kg = serializers.DecimalField(max_digits=14, decimal_places=2)


class WeeklyStatsQuerySerializer(serializers.Serializer):
    weeks = serializers.IntegerField(min_value=1, max_value=52, default=8)


class ProgressQuerySerializer(serializers.Serializer):
    exercise = serializers.CharField(max_length=100)
