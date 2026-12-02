from django.db.models import Q

from accounts.language_utils import canonicalize_language
from accounts.selectors import instructor_ids_for_language, student_profile_get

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
    """Eğitmenin kendi genel duyurularını ve eğitmenlere yönelik sistem duyurularını döndürür."""
    return (
        Announcement.objects.filter(
            Q(instructor=user, is_system_wide=False, target_student__isnull=True)
            | Q(is_system_wide=True, target_role__in=['ALL', 'INSTRUCTOR'], target_student__isnull=True)
        )
        .select_related('instructor')
        .order_by('-created_at')
    )


def announcement_list_for_student(*, user):
    """
    Öğrencinin branşındaki genel eğitmen duyurularını, öğrencilere/tüm sisteme yönelik
    admin duyurularını ve yalnızca giriş yapan öğrenciye özel kişisel notları döndürür.
    """
    student_profile = student_profile_get(user=user)
    student_canonical_lang = (
        canonicalize_language(student_profile.language)
        if student_profile is not None
        else ''
    )

    query = Q(
        is_system_wide=True,
        target_role__in=['ALL', 'STUDENT'],
        target_student__isnull=True,
    )

    if student_canonical_lang:
        matching_instructor_ids = instructor_ids_for_language(
            canonical_language=student_canonical_lang
        )
        query |= Q(
            is_system_wide=False,
            target_student__isnull=True,
            instructor_id__in=matching_instructor_ids,
        )

    if student_profile is not None:
        query |= Q(target_student=student_profile)

    return (
        Announcement.objects.filter(query)
        .select_related('instructor')
        .order_by('-created_at')
    )
