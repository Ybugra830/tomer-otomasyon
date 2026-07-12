from django.contrib import admin
from .models import (
    Question,
    LevelExam,
    StudentExamResult,
    StudentExamSession,
    StudentAdaptiveAnswer,
    StudentExamAssignment,
    StudentAnswer,
    StudentLevelEvaluation,
)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('level', 'language', 'short_text', 'is_reading', 'correct_answer')
    list_filter = ('language', 'level', 'correct_answer', 'is_reading')
    search_fields = ('text', 'reading_text')
    ordering = ('level', 'id')
    fieldsets = (
        ('Soru Bilgileri', {
            'fields': ('language', 'level', 'text', 'is_reading', 'reading_text')
        }),
        ('Şıklar ve Cevap', {
            'fields': ('option_a', 'option_b', 'option_c', 'option_d', 'correct_answer')
        }),
    )

    def short_text(self, obj):
        return obj.text[:100] + "..." if len(obj.text) > 100 else obj.text
    short_text.short_description = 'Soru Metni'


@admin.register(LevelExam)
class LevelExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'language', 'level', 'duration', 'passing_score', 'total_questions')
    list_filter = ('language', 'level')


@admin.register(StudentExamSession)
class StudentExamSessionAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'current_level', 'question_counter', 'correct_counter', 'is_completed', 'started_at')
    list_filter = ('is_completed', 'current_level')
    search_fields = ('student__username', 'student__first_name', 'student__last_name')
    readonly_fields = ('started_at',)
    ordering = ('-started_at',)


@admin.register(StudentAdaptiveAnswer)
class StudentAdaptiveAnswerAdmin(admin.ModelAdmin):
    list_display = ('session', 'question', 'selected_option', 'is_correct')
    list_filter = ('is_correct',)
    search_fields = ('session__student__username',)


@admin.register(StudentExamResult)
class StudentExamResultAdmin(admin.ModelAdmin):
    list_display = ('user', 'exam', 'score', 'is_passed', 'exam_date')
    list_filter = ('is_passed', 'exam')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    readonly_fields = ('exam_date',)
    ordering = ('-exam_date',)


@admin.register(StudentExamAssignment)
class StudentExamAssignmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'status', 'assigned_at')
    list_filter = ('status', 'exam')
    search_fields = ('student__username', 'student__first_name', 'student__last_name')
    readonly_fields = ('assigned_at',)
    ordering = ('-assigned_at',)


@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'question', 'text_answer', 'score', 'is_correct')
    list_filter = ('exam', 'is_correct', 'question__question_type')
    search_fields = ('student__username', 'student__first_name', 'student__last_name', 'text_answer')
    readonly_fields = ('submitted_at',)
    ordering = ('-submitted_at',)


@admin.register(StudentLevelEvaluation)
class StudentLevelEvaluationAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'instructor',
        'evaluated_level',
        'average_score',
        'is_passed',
        'assigned_new_level',
        'created_at',
    )
    list_filter = ('evaluated_level', 'assigned_new_level', 'is_passed', 'created_at')
    search_fields = (
        'student__username',
        'student__first_name',
        'student__last_name',
        'instructor__username',
        'instructor__first_name',
        'instructor__last_name',
    )
    readonly_fields = ('created_at',)
    ordering = ('-created_at', '-id')
