from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from .factories import at, make_workout


def test_weekly_stats_aggregates_and_fills_empty_weeks(auth_api, user, other_user):
    now = timezone.now()
    make_workout(user, performed_at=now, minutes=30, exercises=[("Sentadilla", 3, 10, 100)])
    make_workout(
        user, performed_at=now, minutes=45, exercises=[("Remo", 2, 10, 50), ("Plancha", 3, 1, None)]
    )
    make_workout(other_user, performed_at=now, minutes=999, exercises=[("Sentadilla", 9, 9, 999)])

    weeks = auth_api.get("/api/stats/weekly/?weeks=4").json()

    assert len(weeks) == 4
    assert [w["workouts"] for w in weeks[:3]] == [0, 0, 0]
    current = weeks[-1]
    assert current["workouts"] == 2
    assert current["minutes"] == 75  # not multiplied by the number of exercises
    assert Decimal(current["volume_kg"]) == Decimal("4000")  # 3*10*100 + 2*10*50


def test_weekly_stats_ignores_workouts_older_than_the_window(auth_api, user):
    make_workout(user, performed_at=timezone.now() - timedelta(weeks=10), minutes=60)

    weeks = auth_api.get("/api/stats/weekly/?weeks=2").json()

    assert sum(w["workouts"] for w in weeks) == 0


def test_weekly_stats_validates_weeks(auth_api):
    assert auth_api.get("/api/stats/weekly/?weeks=0").status_code == 400
    assert auth_api.get("/api/stats/weekly/?weeks=100").status_code == 400


def test_personal_records_take_heaviest_set_case_insensitively(auth_api, user, other_user):
    make_workout(user, performed_at=at("2026-12-01T10:00"), exercises=[("Press banca", 3, 8, 80)])
    first_pr = make_workout(
        user, performed_at=at("2026-12-08T10:00"), exercises=[("press BANCA", 3, 5, 90)]
    )
    make_workout(user, performed_at=at("2026-12-15T10:00"), exercises=[("Press banca", 3, 3, 90)])
    make_workout(other_user, exercises=[("Press banca", 1, 1, 200)])

    records = auth_api.get("/api/stats/records/").json()

    assert len(records) == 1
    assert Decimal(records[0]["weight_kg"]) == Decimal("90")
    assert records[0]["workout_id"] == first_pr.id  # first time the record was achieved


def test_exercise_progress_returns_one_point_per_workout_oldest_first(auth_api, user):
    make_workout(user, performed_at=at("2026-12-08T10:00"), exercises=[("Sentadilla", 3, 5, 105)])
    make_workout(
        user,
        performed_at=at("2026-12-01T10:00"),
        exercises=[("Sentadilla", 3, 5, 100), ("sentadilla", 2, 5, 90)],
    )
    make_workout(user, performed_at=at("2026-12-03T10:00"), exercises=[("Remo", 3, 10, 50)])

    points = auth_api.get("/api/stats/progress/?exercise=SENTADILLA").json()

    assert [Decimal(p["max_weight_kg"]) for p in points] == [Decimal("100"), Decimal("105")]
    assert points[0]["total_sets"] == 5
    assert Decimal(points[0]["volume_kg"]) == Decimal("2400")  # 3*5*100 + 2*5*90


def test_exercise_progress_requires_exercise_param(auth_api):
    assert auth_api.get("/api/stats/progress/").status_code == 400
