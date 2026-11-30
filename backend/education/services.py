from pathlib import Path

from django.db import transaction
from django.utils import timezone

from accounts.language_utils import get_instructor_language, get_student_language
from accounts.selectors import student_user_with_profile_get
from analytics.services import experiment_event_log_create
from exams.level_rules import get_student_level_status

from .models import (
    CEFR_LEVEL_CHOICES,
    CourseMaterial,
    InstructorTask,
    LiveClass,
    MaterialCategory,
    StudentCertificate,
    StudentNote,
)
from .selectors import get_task_file_kind


MAX_TASK_FILE_SIZE = 50 * 1024 * 1024
MAX_CERTIFICATE_FILE_SIZE = 10 * 1024 * 1024
CEFR_LEVEL_ORDER = [value for value, _label in CEFR_LEVEL_CHOICES]


class EducationServiceError(Exception):
    """Education servis katmanı taban hatası."""

    status_code = 400


class EducationPermissionError(EducationServiceError):
    status_code = 403


class EducationNotFoundError(EducationServiceError):
    status_code = 404


def _validate_task_file(uploaded_file, *, max_file_size=MAX_TASK_FILE_SIZE):
    if not uploaded_file:
        return 'Görev dosyası zorunludur.'
    if uploaded_file.size > max_file_size:
        return 'Dosya boyutu en fazla 50 MB olabilir.'
    if not get_task_file_kind(uploaded_file.name):
        return (
            'Desteklenmeyen dosya türü. PDF, ses, video, Word belgesi '
            'veya görsel yükleyebilirsiniz.'
        )
    return None


def _validate_certificate_file(uploaded_file, *, max_file_size=MAX_CERTIFICATE_FILE_SIZE):
    if not uploaded_file:
        return 'Sertifika PDF dosyası zorunludur.'
    if uploaded_file.size > max_file_size:
        return 'Sertifika dosyası en fazla 10 MB olabilir.'
    if Path(uploaded_file.name or '').suffix.lower() != '.pdf':
        return 'Sertifika yalnızca PDF formatında yüklenebilir.'
    if (uploaded_file.content_type or '').lower() not in ('application/pdf', 'application/octet-stream'):
        return 'Geçersiz PDF içerik türü.'

    signature = uploaded_file.read(5)
    uploaded_file.seek(0)
    if signature != b'%PDF-':
        return 'Yüklenen dosya geçerli bir PDF değil.'
    return None


def course_material_access_log(*, student, canonical_language, material_count):
    """G3: Öğrencinin ders materyallerine erişimini olay günlüğüne kaydeder."""
    return experiment_event_log_create(
        action_type='MATERIAL_ACCESS',
        task_code='G3',
        actor=student,
        target_type='CourseMaterialList',
        target_id=canonical_language or 'none',
        is_success=True,
        metadata={
            'language': canonical_language or '',
            'material_count': int(material_count),
        },
        apply_duration_cap=False,
    )


@transaction.atomic
def student_note_upsert(*, student, material_id, note_text=''):
    if not material_id:
        raise EducationServiceError('material_id gerekli.')

    try:
        material = CourseMaterial.objects.get(id=material_id)
    except CourseMaterial.DoesNotExist as exc:
        raise EducationNotFoundError('Materyal bulunamadı.') from exc

    note, _created = StudentNote.objects.update_or_create(
        student=student,
        material=material,
        defaults={'note_text': note_text},
    )
    return note


@transaction.atomic
def instructor_material_or_task_upload(
    *,
    instructor,
    title,
    target,
    material_type_name,
    uploaded_file,
    level='B1',
    student_id=None,
    message='',
    max_task_file_size=MAX_TASK_FILE_SIZE,
):
    """
    Eğitmenin tüm sınıfa ders materyali veya bireysel öğrenciye görev yükleme işlemini yürütür.
    """
    if not uploaded_file or not title:
        raise EducationServiceError('Başlık ve dosya zorunludur!')

    file_ext = uploaded_file.name.rsplit('.', 1)[-1].lower() if '.' in uploaded_file.name else ''
    if file_ext in ('mp3', 'wav', 'ogg', 'm4a'):
        auto_icon = 'audio'
    elif file_ext in ('mp4', 'avi', 'mkv', 'mov', 'webm'):
        auto_icon = 'video'
    else:
        auto_icon = 'pdf'

    category, _ = MaterialCategory.objects.get_or_create(
        name=material_type_name or 'Genel',
        defaults={'icon_type': auto_icon},
    )

    instructor_lang = get_instructor_language(instructor)
    target_normalized = str(target or '').strip().lower()

    if target_normalized in ['all_class', 'tüm sınıfa gönder', 'all', 'tum_sinifa']:
        material = CourseMaterial.objects.create(
            title=title,
            category=category,
            language=instructor_lang,
            level=level or 'B1',
            file=uploaded_file,
            file_size=f'{uploaded_file.size / (1024 * 1024):.1f} MB',
            uploaded_by=instructor,
        )
        return {
            'kind': 'material',
            'status_code': 200,
            'payload': {'message': 'Materyal tüm sınıfa başarıyla eklendi!'},
            'instance': material,
        }

    if target_normalized in ['individual', 'bireysel öğrenciye gönder', 'bireysel', 'individual_student']:
        if not student_id:
            raise EducationServiceError('Lütfen bir öğrenci seçin!')

        file_error = _validate_task_file(uploaded_file, max_file_size=max_task_file_size)
        if file_error:
            raise EducationServiceError(file_error)

        student = student_user_with_profile_get(student_id=student_id)
        if student is None:
            raise EducationNotFoundError('Seçilen öğrenci bulunamadı!')

        student_lang = get_student_language(student)
        if not instructor_lang or not student_lang or instructor_lang != student_lang:
            raise EducationServiceError(
                'Yalnızca kendi branşınızdaki öğrencilere görev atayabilirsiniz.'
            )

        task = InstructorTask.objects.create(
            instructor=instructor,
            student=student,
            title=title,
            task_type=material_type_name or 'Genel',
            message=message or '',
            file=uploaded_file,
        )
        return {
            'kind': 'task',
            'status_code': 201,
            'payload': {
                'id': task.id,
                'message': f'Görev {student.first_name} adlı öğrenciye atandı!',
            },
            'instance': task,
        }

    raise EducationServiceError(f'Geçersiz hedef türü: {target}')


@transaction.atomic
def student_task_completion_update(*, student, task_id, is_completed):
    if task_id is None or is_completed is None:
        raise EducationServiceError('task_id ve is_completed zorunludur.')

    try:
        task = InstructorTask.objects.get(id=task_id, student=student)
    except InstructorTask.DoesNotExist as exc:
        raise EducationNotFoundError('Görev bulunamadı veya yetkiniz yok.') from exc

    task.is_completed = bool(is_completed)
    task.save(update_fields=['is_completed'])
    return task


@transaction.atomic
def instructor_certificate_assign(
    *,
    instructor,
    student_id,
    level,
    uploaded_file,
    max_certificate_file_size=MAX_CERTIFICATE_FILE_SIZE,
):
    """
    Eğitmenin kendi branşındaki kesinleşmiş seviyeli öğrenciye PDF sertifika atamasını yapar
    ve G3 olay günlüğüne yazar.
    """
    normalized_level = str(level or '').strip().upper()
    if not student_id:
        raise EducationServiceError('Öğrenci seçimi zorunludur.')
    if normalized_level not in CEFR_LEVEL_ORDER:
        raise EducationServiceError('Geçerli bir sertifika seviyesi seçin.')

    file_error = _validate_certificate_file(
        uploaded_file,
        max_file_size=max_certificate_file_size,
    )
    if file_error:
        raise EducationServiceError(file_error)

    student = student_user_with_profile_get(student_id=student_id)
    if student is None:
        raise EducationNotFoundError('Öğrenci bulunamadı.')

    instructor_language = get_instructor_language(instructor)
    student_language = get_student_language(student)
    if not instructor_language or instructor_language != student_language:
        raise EducationServiceError(
            'Yalnızca kendi branşınızdaki öğrencilere sertifika atayabilirsiniz.'
        )

    level_status = get_student_level_status(student.student_profile)
    confirmed_level = level_status['confirmed_level']
    if not confirmed_level:
        raise EducationServiceError('Öğrencinin kesinleşmiş seviyesi bulunmuyor.')
    if CEFR_LEVEL_ORDER.index(normalized_level) > CEFR_LEVEL_ORDER.index(confirmed_level):
        raise EducationServiceError(
            f'{confirmed_level} seviyesinin üzerinde sertifika atanamaz.'
        )

    old_file_name = None
    certificate = (
        StudentCertificate.objects.select_for_update()
        .filter(student=student, level=normalized_level)
        .first()
    )
    created = certificate is None
    if created:
        certificate = StudentCertificate(
            student=student,
            instructor=instructor,
            level=normalized_level,
        )
    else:
        old_file_name = certificate.certificate_file.name
        certificate.instructor = instructor
        certificate.created_at = timezone.now()

    certificate.certificate_file = uploaded_file
    certificate.full_clean()
    certificate.save()

    if old_file_name and old_file_name != certificate.certificate_file.name:
        storage = certificate.certificate_file.storage
        transaction.on_commit(
            lambda name=old_file_name, file_storage=storage: file_storage.delete(name)
        )

    experiment_event_log_create(
        action_type='CERTIFICATE_ASSIGN',
        task_code='G3',
        actor=instructor,
        target_type='StudentCertificate',
        target_id=str(certificate.id),
        is_success=True,
        metadata={
            'student_id': student.id,
            'level': certificate.level,
            'created': created,
        },
        apply_duration_cap=False,
    )

    return certificate, created


@transaction.atomic
def instructor_live_class_create(*, instructor, meet_link):
    cleaned_link = str(meet_link or '').strip()
    if not cleaned_link:
        raise EducationServiceError('meet_link zorunludur.')

    LiveClass.objects.filter(instructor=instructor, is_active=True).update(is_active=False)
    return LiveClass.objects.create(
        instructor=instructor,
        meet_link=cleaned_link,
        is_active=True,
    )


@transaction.atomic
def instructor_live_class_end(*, instructor):
    return LiveClass.objects.filter(instructor=instructor, is_active=True).update(is_active=False)
