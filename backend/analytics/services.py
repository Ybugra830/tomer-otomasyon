from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import ExperimentEventLog


MAX_TASK_DURATION_SECONDS = 300.0
EXPERIMENT_TASK_CODES = {'G1', 'G2', 'G3', 'G4', 'G5', 'G6'}


def _compute_duration_and_outcome(
    *,
    started_at,
    finished_at,
    duration_seconds,
    is_success,
    error_type,
    is_technical_interruption,
    task_code,
    apply_duration_cap,
):
    if duration_seconds is not None:
        raw_duration = max(0.0, float(duration_seconds))
    elif started_at and finished_at:
        raw_duration = max(0.0, (finished_at - started_at).total_seconds())
    else:
        raw_duration = 0.0

    should_apply_cap = apply_duration_cap
    if should_apply_cap is None:
        should_apply_cap = str(task_code or '').upper() in EXPERIMENT_TASK_CODES

    resolved_success = bool(is_success)
    resolved_error_type = (error_type or '').strip()

    if is_technical_interruption:
        # Teknik kesintiler kullanıcı hatasından ayrıştırılır; ham süre üst sınırla korunur.
        resolved_duration = round(min(raw_duration, MAX_TASK_DURATION_SECONDS), 3)
        return resolved_duration, resolved_success, resolved_error_type

    if should_apply_cap:
        if raw_duration > MAX_TASK_DURATION_SECONDS:
            resolved_duration = MAX_TASK_DURATION_SECONDS
            resolved_success = False
            if not resolved_error_type:
                resolved_error_type = 'TIMEOUT_EXCEEDED'
        elif not resolved_success:
            resolved_duration = MAX_TASK_DURATION_SECONDS
        else:
            resolved_duration = round(raw_duration, 3)
    else:
        resolved_duration = round(min(raw_duration, MAX_TASK_DURATION_SECONDS), 3)

    return resolved_duration, resolved_success, resolved_error_type


@transaction.atomic
def experiment_event_log_create(
    *,
    action_type,
    actor=None,
    participant_code='',
    task_code='',
    condition='B',
    task_set='',
    target_type='',
    target_id='',
    started_at=None,
    finished_at=None,
    duration_seconds=None,
    is_success=True,
    error_type='',
    is_technical_interruption=False,
    metadata=None,
    apply_duration_cap=None,
):
    """
    ExperimentEventLog tablosu için tek yetkili yazma servisidir.
    TÜBİTAK 2209-A 300 saniye görev üst sınırı ve teknik kesinti ayrımını uygular.
    """
    now = timezone.now()
    resolved_started_at = started_at or now
    resolved_finished_at = finished_at or now
    normalized_task_code = str(task_code or '').strip().upper()
    normalized_condition = str(condition or 'B').strip().upper()
    if normalized_condition not in {'A', 'B'}:
        normalized_condition = 'B'

    resolved_duration, resolved_success, resolved_error_type = _compute_duration_and_outcome(
        started_at=resolved_started_at,
        finished_at=resolved_finished_at,
        duration_seconds=duration_seconds,
        is_success=is_success,
        error_type=error_type,
        is_technical_interruption=bool(is_technical_interruption),
        task_code=normalized_task_code,
        apply_duration_cap=apply_duration_cap,
    )

    return ExperimentEventLog.objects.create(
        participant_code=str(participant_code or '').strip(),
        task_code=normalized_task_code,
        condition=normalized_condition,
        task_set=str(task_set or '').strip(),
        action_type=str(action_type).strip(),
        actor=actor if getattr(actor, 'is_authenticated', False) else None,
        target_type=str(target_type or '').strip(),
        target_id=str(target_id or '').strip(),
        started_at=resolved_started_at,
        finished_at=resolved_finished_at,
        duration_seconds=resolved_duration,
        is_success=resolved_success,
        error_type=resolved_error_type,
        is_technical_interruption=bool(is_technical_interruption),
        metadata=metadata if isinstance(metadata, dict) else {},
    )


@transaction.atomic
def purge_user_experiment_logs(*, user):
    """Kullanıcının aktörü veya doğrudan hedefi olduğu deney olay günlüklerini kalıcı siler."""
    ExperimentEventLog.objects.filter(
        Q(actor=user)
        | (
            Q(target_id=str(user.id))
            & Q(target_type__in=('Student', 'StudentProfile', 'Instructor'))
        )
    ).delete()
    return []
