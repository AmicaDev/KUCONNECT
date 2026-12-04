from django.contrib import admin

from .models import Quiz, QuizAttempt, QuizQuestion


class QuizQuestionInline(admin.TabularInline):
    model = QuizQuestion
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("course_code", "title", "department", "campus", "difficulty", "is_active")
    list_filter = ("campus", "department", "difficulty", "is_active")
    search_fields = ("title", "course_code")
    inlines = [QuizQuestionInline]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "quiz", "campus", "score", "total", "completed_at")
    list_filter = ("campus", "quiz")
