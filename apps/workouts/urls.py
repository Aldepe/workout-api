from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ExerciseProgressView, PersonalRecordsView, WeeklyStatsView, WorkoutViewSet

router = DefaultRouter()
router.register("workouts", WorkoutViewSet, basename="workout")

urlpatterns = [
    path("stats/weekly/", WeeklyStatsView.as_view(), name="stats-weekly"),
    path("stats/records/", PersonalRecordsView.as_view(), name="stats-records"),
    path("stats/progress/", ExerciseProgressView.as_view(), name="stats-progress"),
    *router.urls,
]
