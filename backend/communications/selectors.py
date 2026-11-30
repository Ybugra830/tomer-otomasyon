from django.db.models import Q

from accounts.language_utils import get_student_language
from accounts.selectors import instructor_ids_for_language

from .models import Announcement


def announcement_list_for_admin(*, target_role=None, priority=None):
    """Admin paneli için sistem geneli duyuruları N+1 olmadan listeler."""
    queryset = (
        Announcement.objects.filter(is_system_wide=True)
        .select_related('instructor')
        .order_by('-created_at')
    )
    if target_role:
        normalized_role = str(target_role).strip().upper()
        if normalized_role in ('ALL', 'STUDENT', 'INSTRUCTOR'):
            queryset = queryset.filter(target_role=normalized_role)
    if priority:
        normalized_priority = str(priority).strip().lower()
        if normalized_priority in ('normal', 'urgent'):
            queryset = queryset.filter(priority=normalized_priority)
    return queryset


def announcement_get_for_admin(*, announcement_id):
    return (
        Announcement.objects.filter(id=announcement_id, is_system_wide=True)
        .select_related('instructor')
        .first()
    )


def announcement_list_for_instructor(*, user):
    """Eğitmenin kendi duyurularını ve eğitmenlere yönelik sistem duyurularını döndürür."""
    return (
        Announcement.objects.filter(
            Q(instructor=user, is_system_wide=False)
            | Q(is_system_wide=True, target_role__in=['ALL', 'INSTRUCTOR'])
        )
        .select_related('instructor')
        .order_by('-created_at')
    )


def announcement_list_for_student(*, user):
    """
    Öğrencinin branşındaki eğitmen duyuruları ile öğrencilere/tüm sisteme yönelik
    admin duyurularını modül sınırlarına uyarak döndürür.
    """
    student_canonical_lang = get_student_language(user)
    query = Q(is_system_wide=True, target_role__in=['ALL', 'STUDENT'])

    if student_canonical_lang:
        matching_instructor_ids = instructor_ids_for_language(
            canonical_language=student_canonical_lang
        )
        query |= Q(is_system_wide=False, instructor_id__in=matching_instructor_ids)

    return (
        Announcement.objects.filter(query)
        .select_related('instructor')
        .order_by('-created_at')
    )
