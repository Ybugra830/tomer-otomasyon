from django.contrib import admin

from .models import ExperimentEventLog


@admin.register(ExperimentEventLog)
class ExperimentEventLogAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'participant_code',
        'task_code',
        'condition',
        'action_type',
        'duration_seconds',
        'is_success',
        'is_technical_interruption',
        'created_at',
    )
    list_filter = ('task_code', 'condition', 'is_success', 'is_technical_interruption')
    search_fields = ('participant_code', 'action_type', 'target_type', 'target_id')
    readonly_fields = ('created_at',)
