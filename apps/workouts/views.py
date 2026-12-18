from django.db import transaction
from rest_framework import viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.idempotency import IdempotentCreateMixin
from apps.core.pagination import DefaultCursorPagination

from . import selectors, stats
from .models import Workout
from .serializers import (
    ProgressQuerySerializer,
    WeeklyStatsQuerySerializer,
    WorkoutFilterSerializer,
    WorkoutSerializer,
)
from .tasks import on_workouts_changed

CACHE_HEADER = "X-Cache"


class WorkoutCursorPagination(DefaultCursorPagination):
    ordering = ("-performed_at", "-id")


class WorkoutViewSet(IdempotentCreateMixin, viewsets.ModelViewSet):
    """CRUD of the authenticated user's workouts.

    Other users' workouts are invisible (404, not 403) so ids can't be probed.
    Creation requires an Idempotency-Key (ADR-0012).
    """

    serializer_class = WorkoutSerializer
    pagination_class = WorkoutCursorPagination

    def get_queryset(self):
        if self.action != "list":
            return selectors.workouts_for_user(self.request.user)
        filters = WorkoutFilterSerializer.from_query_params(self.request.query_params)
        filters.is_valid(raise_exception=True)
        params = filters.validated_data
        return selectors.workouts_for_user(
            self.request.user,
            date_from=params.get("date_from"),
            date_to=params.get("date_to"),
            workout_type=params.get("type"),
        )

    def find_by_idempotency_key(self, key) -> Workout | None:
        return self.get_queryset().filter(idempotency_key=key).first()

    def perform_create(self, serializer: WorkoutSerializer, **idempotency) -> None:
        workout = serializer.save(user=self.request.user, **idempotency)
        self._schedule_cache_refresh(self._exercise_names(workout))

    def perform_update(self, serializer: WorkoutSerializer) -> None:
        before = self._exercise_names(serializer.instance)
        workout = serializer.save()
        self._schedule_cache_refresh(before | self._exercise_names(workout))

    def perform_destroy(self, instance: Workout) -> None:
        names = self._exercise_names(instance)
        instance.delete()
        self._schedule_cache_refresh(names)

    @staticmethod
    def _exercise_names(workout: Workout) -> set[str]:
        return set(workout.exercises.values_list("name", flat=True))

    def _schedule_cache_refresh(self, exercises: set[str]) -> None:
        # After commit, never before: a concurrent read must not re-cache
        # pre-commit data (ADR-0014).
        user_id = self.request.user.pk
        transaction.on_commit(lambda: on_workouts_changed(user_id, exercises))


def cached_response(data: list[dict], hit: bool) -> Response:
    return Response(data, headers={CACHE_HEADER: "HIT" if hit else "MISS"})


class WeeklyStatsView(APIView):
    def get(self, request: Request) -> Response:
        query = WeeklyStatsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        weeks = query.validated_data["weeks"]
        data, hit = stats.get_or_compute(
            stats.weekly_key(request.user.pk, weeks),
            lambda: stats.compute_weekly(request.user, weeks),
        )
        return cached_response(data, hit)


class PersonalRecordsView(APIView):
    def get(self, request: Request) -> Response:
        data, hit = stats.get_or_compute(
            stats.records_key(request.user.pk),
            lambda: stats.compute_records(request.user),
        )
        return cached_response(data, hit)


class ExerciseProgressView(APIView):
    def get(self, request: Request) -> Response:
        query = ProgressQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        exercise = query.validated_data["exercise"]
        data, hit = stats.get_or_compute(
            stats.progress_key(request.user.pk, exercise),
            lambda: stats.compute_progress(request.user, exercise),
        )
        return cached_response(data, hit)
