from rest_framework import viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import DefaultCursorPagination

from . import selectors
from .serializers import (
    ProgressQuerySerializer,
    WeeklyStatsQuerySerializer,
    WorkoutFilterSerializer,
    WorkoutSerializer,
)


class WorkoutCursorPagination(DefaultCursorPagination):
    ordering = ("-performed_at", "-id")


class WorkoutViewSet(viewsets.ModelViewSet):
    """CRUD of the authenticated user's workouts.

    Other users' workouts are invisible (404, not 403) so ids can't be probed.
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

    def perform_create(self, serializer: WorkoutSerializer) -> None:
        serializer.save(user=self.request.user)


class WeeklyStatsView(APIView):
    def get(self, request: Request) -> Response:
        query = WeeklyStatsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return Response(selectors.weekly_stats(request.user, **query.validated_data))


class PersonalRecordsView(APIView):
    def get(self, request: Request) -> Response:
        return Response(selectors.personal_records(request.user))


class ExerciseProgressView(APIView):
    def get(self, request: Request) -> Response:
        query = ProgressQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        return Response(selectors.exercise_progress(request.user, **query.validated_data))
