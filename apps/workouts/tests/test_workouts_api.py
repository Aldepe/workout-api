import pytest

from apps.workouts.models import Exercise, Workout

from .factories import at, make_workout

PAYLOAD = {
    "workout_type": "strength",
    "performed_at": "2026-12-10T18:00:00Z",
    "duration_minutes": 55,
    "notes": "Pierna",
    "exercises": [
        {"name": "Sentadilla", "sets": 4, "reps": 8, "weight_kg": "100.00"},
        {"name": "  Peso   muerto ", "sets": 3, "reps": 5, "weight_kg": "120.00"},
    ],
}


def test_create_workout_with_nested_exercises(auth_api, user, idem_key):
    response = auth_api.post("/api/workouts/", PAYLOAD, format="json", **idem_key)

    assert response.status_code == 201
    body = response.json()
    assert [e["name"] for e in body["exercises"]] == ["Sentadilla", "Peso muerto"]
    assert [e["order"] for e in body["exercises"]] == [0, 1]
    assert Workout.objects.get().user == user


def test_create_is_atomic_when_an_exercise_is_invalid(auth_api, idem_key):
    payload = {**PAYLOAD, "exercises": [*PAYLOAD["exercises"], {"name": "Remo", "sets": 0}]}

    response = auth_api.post("/api/workouts/", payload, format="json", **idem_key)

    assert response.status_code == 400
    assert Workout.objects.count() == 0
    assert Exercise.objects.count() == 0


def test_update_replaces_the_exercise_list(auth_api, user):
    workout = make_workout(user, exercises=[("Press banca", 3, 10, 60)])
    payload = {**PAYLOAD, "exercises": [{"name": "Dominadas", "sets": 3, "reps": 8}]}

    response = auth_api.put(f"/api/workouts/{workout.id}/", payload, format="json")

    assert response.status_code == 200
    assert [e["name"] for e in response.json()["exercises"]] == ["Dominadas"]
    assert Exercise.objects.filter(workout=workout).count() == 1


def test_users_cannot_see_or_touch_other_users_workouts(auth_api, other_user):
    foreign = make_workout(other_user)

    assert auth_api.get("/api/workouts/").json()["results"] == []
    assert auth_api.get(f"/api/workouts/{foreign.id}/").status_code == 404
    assert auth_api.delete(f"/api/workouts/{foreign.id}/").status_code == 404
    assert Workout.objects.filter(id=foreign.id).exists()


def test_list_filters_by_date_range_and_type(auth_api, user):
    make_workout(user, performed_at=at("2026-11-01T10:00"), workout_type="cardio")
    inside = make_workout(user, performed_at=at("2026-12-05T10:00"), workout_type="strength")
    make_workout(user, performed_at=at("2026-12-06T10:00"), workout_type="cardio")

    response = auth_api.get("/api/workouts/?from=2026-12-01&to=2026-12-31&type=strength")

    assert [w["id"] for w in response.json()["results"]] == [inside.id]


def test_list_rejects_invalid_filters(auth_api):
    assert auth_api.get("/api/workouts/?from=2026-12-31&to=2026-12-01").status_code == 400
    assert auth_api.get("/api/workouts/?type=yoga").status_code == 400


def test_cursor_pagination_walks_newest_first_without_duplicates(auth_api, user):
    created = [
        make_workout(user, performed_at=at(f"2026-12-{day:02d}T10:00")) for day in range(1, 6)
    ]

    seen, url = [], "/api/workouts/?page_size=2"
    while url:
        page = auth_api.get(url).json()
        seen += [w["id"] for w in page["results"]]
        url = page["next"]

    assert seen == [w.id for w in reversed(created)]


@pytest.mark.parametrize("workouts", [1, 10])
def test_list_query_count_does_not_grow_with_rows(
    auth_api, user, workouts, django_assert_num_queries
):
    for _ in range(workouts):
        make_workout(user, exercises=[("Remo", 3, 10, 50), ("Curl", 3, 12, 15)])

    # 1 query for the page of workouts + 1 prefetch for all their exercises.
    with django_assert_num_queries(2):
        auth_api.get("/api/workouts/")
