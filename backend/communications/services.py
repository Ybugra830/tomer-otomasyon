from django.db import transaction
from django.db.models import Q

from analytics.services import experiment_event_log_create

from .models import Announcement
from .selectors import announcement_get_for_admin


class CommunicationServiceError(Exception):
    status_code = 400


class AnnouncementNotFoundError(CommunicationServiceError):
    status_code = 404


class AnnouncementPermissionError(CommunicationServiceError):
    status_code = 403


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
def announcement_delete_by_instructor(*, instructor_user, announcement_id):
    """Eğitmenin yalnızca kendi oluşturduğu (sistem geneli olmayan) duyuruyu silmesini sağlar."""
    announcement = Announcement.objects.filter(id=announcement_id).first()
    if announcement is None:
        raise AnnouncementNotFoundError('Duyuru bulunamadı.')
    if announcement.is_system_wide or announcement.instructor_id != instructor_user.id:
        raise AnnouncementPermissionError('Yalnızca kendi oluşturduğunuz duyuruları silebilirsiniz.')
    announcement.delete()
    return True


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


@transaction.atomic
def purge_user_communication_records(*, user):
    """Kullanıcının oluşturduğu veya kişisel hedefi olduğu duyuruları kalıcı olarak siler."""
    Announcement.objects.filter(
        Q(instructor=user) | Q(target_student__user=user)
    ).delete()
    return []
