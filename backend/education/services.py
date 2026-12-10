from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q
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
from .selectors import get_task_file_kind, student_can_access_material


MAX_TASK_FILE_SIZE = 50 * 1024 * 1024
MAX_CERTIFICATE_FILE_SIZE = 10 * 1024 * 1024
CEFR_LEVEL_ORDER = [value for value, _label in CEFR_LEVEL_CHOICES]
SUPPORTED_LANGUAGES = {'turkce', 'ingilizce', 'almanca'}
LIVE_LINK_VALIDATOR = URLValidator(schemes=['http', 'https'])


def _parse_positive_int(raw_value, field_name):
    if isinstance(raw_value, bool) or raw_value in (None, ''):
        raise EducationServiceError(f'{field_name} geçerli bir pozitif tam sayı olmalıdır.')
    try:
        parsed = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise EducationServiceError(f'{field_name} geçerli bir pozitif tam sayı olmalıdır.') from exc
    if parsed <= 0:
        raise EducationServiceError(f'{field_name} geçerli bir pozitif tam sayı olmalıdır.')
    return parsed


def _parse_bool(raw_value, field_name):
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, str):
        lowered = raw_value.strip().lower()
        if lowered in ('true', '1', 'yes'):
            return True
        if lowered in ('false', '0', 'no'):
            return False
    if isinstance(raw_value, int) and raw_value in (0, 1):
        return bool(raw_value)
    raise EducationServiceError(f'{field_name} geçerli bir mantıksal değer olmalıdır.')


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
    parsed_material_id = _parse_positive_int(material_id, 'material_id')

    material = CourseMaterial.objects.filter(id=parsed_material_id).first()
    if material is None:
        raise EducationNotFoundError('Materyal bulunamadı.')

    if not student_can_access_material(student=student, material=material):
        raise EducationPermissionError('Bu materyale not ekleme yetkiniz yok.')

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

    file_error = _validate_task_file(uploaded_file, max_file_size=max_task_file_size)
    if file_error:
        raise EducationServiceError(file_error)

    instructor_lang = get_instructor_language(instructor)
    if instructor_lang not in SUPPORTED_LANGUAGES:
        raise EducationPermissionError('Eğitmen branşı tanımlı değil.')

    target_normalized = str(target or '').strip().lower()

    if target_normalized in ['all_class', 'tüm sınıfa gönder', 'all', 'tum_sinifa']:
        normalized_level = str(level or 'B1').strip().upper()
        if normalized_level not in CEFR_LEVEL_ORDER:
            raise EducationServiceError('Geçerli bir kur seviyesi (A1-C2) seçiniz.')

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
        material = CourseMaterial.objects.create(
            title=title,
            category=category,
            language=instructor_lang,
            level=normalized_level,
            file=uploaded_file,
            file_size=f'{uploaded_file.size / (1024 * 1024):.1f} MB',
            uploaded_by=instructor,
        )
        return {
            'kind': 'material',
            'status_code': 200,
            'payload': {
                'id': material.id,
                'message': 'Materyal tüm sınıfa başarıyla eklendi!',
            },
            'instance': material,
        }

    if target_normalized in ['individual', 'bireysel öğrenciye gönder', 'bireysel', 'individual_student']:
        if not student_id:
            raise EducationServiceError('Lütfen bir öğrenci seçin!')
        parsed_student_id = _parse_positive_int(student_id, 'student_id')

        student = student_user_with_profile_get(student_id=parsed_student_id)
        if student is None:
            raise EducationNotFoundError('Seçilen öğrenci bulunamadı!')

        student_lang = get_student_language(student)
        if not student_lang or instructor_lang != student_lang:
            raise EducationPermissionError(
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
    parsed_task_id = _parse_positive_int(task_id, 'task_id')
    resolved_completed = _parse_bool(is_completed, 'is_completed')

    try:
        task = InstructorTask.objects.get(id=parsed_task_id, student=student)
    except InstructorTask.DoesNotExist as exc:
        raise EducationNotFoundError('Görev bulunamadı veya yetkiniz yok.') from exc

    task.is_completed = resolved_completed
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
    parsed_student_id = _parse_positive_int(student_id, 'student_id')
    if normalized_level not in CEFR_LEVEL_ORDER:
        raise EducationServiceError('Geçerli bir sertifika seviyesi seçin.')

    file_error = _validate_certificate_file(
        uploaded_file,
        max_file_size=max_certificate_file_size,
    )
    if file_error:
        raise EducationServiceError(file_error)

    student = student_user_with_profile_get(student_id=parsed_student_id)
    if student is None:
        raise EducationNotFoundError('Öğrenci bulunamadı.')

    profile = getattr(student, 'student_profile', None)
    if profile is None:
        raise EducationNotFoundError('Öğrenci profili bulunamadı.')

    instructor_language = get_instructor_language(instructor)
    student_language = get_student_language(student)
    if not instructor_language or instructor_language != student_language:
        raise EducationPermissionError(
            'Yalnızca kendi branşınızdaki öğrencilere sertifika atayabilirsiniz.'
        )

    level_status = get_student_level_status(profile)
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
    try:
        LIVE_LINK_VALIDATOR(cleaned_link)
    except ValidationError as exc:
        raise EducationServiceError(
            'Geçerli bir http:// veya https:// canlı ders bağlantısı giriniz.'
        ) from exc

    LiveClass.objects.filter(instructor=instructor, is_active=True).update(is_active=False)
    return LiveClass.objects.create(
        instructor=instructor,
        meet_link=cleaned_link,
        is_active=True,
    )


@transaction.atomic
def instructor_live_class_end(*, instructor):
    return LiveClass.objects.filter(instructor=instructor, is_active=True).update(is_active=False)


@transaction.atomic
def instructor_material_delete(*, instructor, material_id):
    """Eğitmenin kendi yüklediği ders materyalini ve fiziksel dosyasını güvenli biçimde siler."""
    parsed_id = _parse_positive_int(material_id, 'material_id')
    material = CourseMaterial.objects.filter(id=parsed_id).first()
    if material is None:
        raise EducationNotFoundError('Materyal bulunamadı.')
    if material.uploaded_by_id != instructor.id:
        raise EducationPermissionError('Yalnızca kendi yüklediğiniz materyalleri silebilirsiniz.')

    file_ref = (material.file.storage, material.file.name) if material.file and material.file.name else None
    material.delete()
    if file_ref is not None:
        storage, file_name = file_ref
        transaction.on_commit(lambda name=file_name, file_storage=storage: file_storage.delete(name))
    return True


@transaction.atomic
def instructor_task_delete(*, instructor, task_id):
    """Eğitmenin kendi oluşturduğu bireysel öğrenci görevini ve dosyalarını güvenli biçimde siler."""
    parsed_id = _parse_positive_int(task_id, 'task_id')
    task = InstructorTask.objects.filter(id=parsed_id).first()
    if task is None:
        raise EducationNotFoundError('Görev bulunamadı.')
    if task.instructor_id != instructor.id:
        raise EducationPermissionError('Yalnızca kendi oluşturduğunuz görevleri silebilirsiniz.')

    files_to_delete = []
    if task.file and task.file.name:
        files_to_delete.append((task.file.storage, task.file.name))
    if task.supplementary_file and task.supplementary_file.name:
        files_to_delete.append((task.supplementary_file.storage, task.supplementary_file.name))

    task.delete()
    for storage, file_name in files_to_delete:
        transaction.on_commit(lambda name=file_name, file_storage=storage: file_storage.delete(name))
    return True


@transaction.atomic
def purge_user_education_records(*, user):
    """
    Kullanıcıya bağlı sertifika (on_delete=PROTECT), eğitmen görevi, öğrenci notu
    ve canlı ders kayıtlarını kalıcı olarak siler; ortak ders materyallerini
    koruyarak uploaded_by bağını kaldırır.
    transaction.on_commit ile silinmek üzere (storage, file_name) listesi döndürür.
    """
    files_to_delete = []

    certificates = list(
        StudentCertificate.objects.filter(Q(student=user) | Q(instructor=user))
    )
    for cert in certificates:
        if cert.certificate_file and cert.certificate_file.name:
            files_to_delete.append((cert.certificate_file.storage, cert.certificate_file.name))
    StudentCertificate.objects.filter(Q(student=user) | Q(instructor=user)).delete()

    tasks = list(
        InstructorTask.objects.filter(Q(student=user) | Q(instructor=user))
    )
    for task in tasks:
        if task.file and task.file.name:
            files_to_delete.append((task.file.storage, task.file.name))
        if task.supplementary_file and task.supplementary_file.name:
            files_to_delete.append((task.supplementary_file.storage, task.supplementary_file.name))
    InstructorTask.objects.filter(Q(student=user) | Q(instructor=user)).delete()

    StudentNote.objects.filter(student=user).delete()
    LiveClass.objects.filter(instructor=user).delete()
    CourseMaterial.objects.filter(uploaded_by=user).update(uploaded_by=None)

    return files_to_delete
