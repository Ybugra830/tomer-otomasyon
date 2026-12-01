from django.db import transaction

from analytics.services import experiment_event_log_create

from .models import Announcement
from .selectors import announcement_get_for_admin


class CommunicationServiceError(Exception):
    status_code = 400


class AnnouncementNotFoundError(CommunicationServiceError):
    status_code = 404


@transaction.atomic
def announcement_create_by_admin(
    *,
    admin_user,
    title,
    content,
    target_role='ALL',
    priority='normal',
):
    """Yönetici tarafından sistem geneli duyuru oluşturur ve olay günlüğüne kaydeder."""
    announcement = Announcement.objects.create(
        instructor=admin_user,
        title=title.strip(),
        content=content.strip(),
        is_system_wide=True,
        target_role=target_role,
        priority=priority,
    )

    experiment_event_log_create(
        action_type='ADMIN_ANNOUNCEMENT_CREATE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Announcement',
        target_id=str(announcement.id),
        is_success=True,
        metadata={'target_role': target_role, 'priority': priority},
        apply_duration_cap=False,
    )
    return announcement


@transaction.atomic
def announcement_delete_by_admin(*, admin_user, announcement_id):
    """Yönetici tarafından sistem duyurusunu siler ve olay günlüğüne kaydeder."""
    announcement = announcement_get_for_admin(announcement_id=announcement_id)
    if announcement is None:
        raise AnnouncementNotFoundError('Duyuru bulunamadı.')

    target_id = str(announcement.id)
    target_role = announcement.target_role
    announcement.delete()

    experiment_event_log_create(
        action_type='ADMIN_ANNOUNCEMENT_DELETE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Announcement',
        target_id=target_id,
        is_success=True,
        metadata={'target_role': target_role},
        apply_duration_cap=False,
    )
    return True


@transaction.atomic
def announcement_create_by_instructor(*, instructor_user, title, content):
    """Eğitmen tarafından kendi branş öğrencilerine yönelik duyuru oluşturur."""
    return Announcement.objects.create(
        instructor=instructor_user,
        title=title.strip(),
        content=content.strip(),
        is_system_wide=False,
        target_role='STUDENT',
        priority='normal',
    )


@transaction.atomic
def create_personal_announcement(instructor, student_profile, title, content):
    """Belirli bir öğrenciye özel kişisel duyuru/değerlendirme bildirimi oluşturur."""
    cleaned_title = str(title or '').strip()
    cleaned_content = str(content or '').strip()
    if not cleaned_title or not cleaned_content or student_profile is None:
        return None
    return Announcement.objects.create(
        instructor=instructor,
        target_student=student_profile,
        title=cleaned_title,
        content=cleaned_content,
        is_system_wide=False,
        target_role='STUDENT',
        priority='normal',
    )
