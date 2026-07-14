from accounts.models import StudentProfile
from django.db.models import Exists, OuterRef

from .models import StudentExamResult, StudentExamSession, StudentLevelEvaluation


def normalize_student_level(value):
    """Return a canonical CEFR level or None for empty/legacy placeholder values."""
    normalized = str(value or '').strip().upper()
    valid_levels = {key for key, _label in StudentProfile.LEVEL_CHOICES}
    return normalized if normalized in valid_levels else None


def annotate_level_confirmation(queryset):
    """Add confirmation evidence without issuing per-student queries."""
    return queryset.annotate(
        has_exam_result=Exists(
            StudentExamResult.objects.filter(user_id=OuterRef('user_id'))
        ),
        has_completed_exam_session=Exists(
            StudentExamSession.objects.filter(
                student_id=OuterRef('user_id'),
                is_completed=True,
            )
        ),
        has_level_evaluation=Exists(
            StudentLevelEvaluation.objects.filter(student_id=OuterRef('user_id'))
        ),
    )


def get_student_level_status(profile):
    """Separate the registration estimate from a level backed by a completed result."""
    estimated_level = normalize_student_level(getattr(profile, 'level', None))
    if profile is None or estimated_level is None:
        return {
            'estimated_level': estimated_level,
            'confirmed_level': None,
        }

    annotated_confirmation = (
        getattr(profile, 'has_exam_result', None),
        getattr(profile, 'has_completed_exam_session', None),
        getattr(profile, 'has_level_evaluation', None),
    )
    if all(value is not None for value in annotated_confirmation):
        has_confirmation = any(annotated_confirmation)
    else:
        student_id = profile.user_id
        has_confirmation = (
            StudentExamResult.objects.filter(user_id=student_id).exists()
            or StudentExamSession.objects.filter(
                student_id=student_id,
                is_completed=True,
            ).exists()
            or StudentLevelEvaluation.objects.filter(student_id=student_id).exists()
        )

    return {
        'estimated_level': estimated_level,
        'confirmed_level': estimated_level if has_confirmation else None,
    }
