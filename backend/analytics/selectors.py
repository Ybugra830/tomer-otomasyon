from .models import ExperimentEventLog


def experiment_event_list_for_admin(
    *,
    participant_code=None,
    task_code=None,
    condition=None,
    is_technical_interruption=None,
    action_type=None,
):
    queryset = ExperimentEventLog.objects.select_related('actor').order_by('-created_at')

    if participant_code:
        queryset = queryset.filter(participant_code__iexact=participant_code.strip())
    if task_code:
        queryset = queryset.filter(task_code__iexact=task_code.strip())
    if condition:
        queryset = queryset.filter(condition__iexact=condition.strip())
    if action_type:
        queryset = queryset.filter(action_type__iexact=action_type.strip())
    if is_technical_interruption is not None:
        normalized = str(is_technical_interruption).strip().lower()
        if normalized in ('true', '1', 'yes'):
            queryset = queryset.filter(is_technical_interruption=True)
        elif normalized in ('false', '0', 'no'):
            queryset = queryset.filter(is_technical_interruption=False)

    return queryset
