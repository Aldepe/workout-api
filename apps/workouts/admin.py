from django.contrib import admin

from .models import Exercise, Workout


class ExerciseInline(admin.TabularInline):
    model = Exercise
    extra = 0


@admin.register(Workout)
class WorkoutAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "workout_type", "performed_at", "duration_minutes")
    list_filter = ("workout_type",)
    list_select_related = ("user",)
    inlines = [ExerciseInline]
