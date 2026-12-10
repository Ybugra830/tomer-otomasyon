from pathlib import Path

from accounts.language_utils import (
    canonicalize_language,
    get_instructor_language,
    get_student_language,
)
from accounts.permissions import _is_admin
from accounts.selectors import (
    instructor_ids_for_language,
    student_profile_queryset_for_user,
    student_profiles_for_language,
)
from exams.level_rules import annotate_level_confirmation, get_student_level_status

from .models import (
    CEFR_LEVEL_CHOICES,
    CourseMaterial,
    InstructorTask,
    LiveClass,
    MaterialCategory,
    StudentCertificate,
    StudentNote,
)


CEFR_LEVEL_ORDER = [value for value, _label in CEFR_LEVEL_CHOICES]


TASK_FILE_KINDS = {
    '.pdf': 'pdf',
    '.mp3': 'audio',
    '.wav': 'audio',
    '.ogg': 'audio',
    '.m4a': 'audio',
    '.mp4': 'video',
    '.webm': 'video',
    '.doc': 'document',
    '.docx': 'document',
    '.jpg': 'image',
    '.jpeg': 'image',
    '.png': 'image',
    '.gif': 'image',
    '.webp': 'image',
}


def get_task_file_kind(file_name):
    return TASK_FILE_KINDS.get(Path(file_name or '').suffix.lower())


def _student_profile_with_confirmation_get(*, student):
    return annotate_level_confirmation(
        student_profile_queryset_for_user(user=student)
    ).first()


def eligible_material_levels(confirmed_level):
    normalized = str(confirmed_level or '').strip().upper()
    if normalized not in CEFR_LEVEL_ORDER:
        return []
    return CEFR_LEVEL_ORDER[:CEFR_LEVEL_ORDER.index(normalized) + 1]


def student_can_access_material(*, student, material):
    profile = _student_profile_with_confirmation_get(student=student)
    if profile is None:
        return False
    student_lang = canonicalize_language(profile.language)
    confirmed_level = get_student_level_status(profile)['confirmed_level']
    allowed_levels = eligible_material_levels(confirmed_level)
    if not student_lang or not allowed_levels:
        return False
    return (
        canonicalize_language(material.language) == student_lang
        and str(material.level or '').strip().upper() in allowed_levels
    )


def course_materials_for_student(*, student):
    """
    Öğrencinin diline ve kesinleşmiş kur seviyesine (ve alt kurlarına) ait ders materyallerini döndürür.
    Profil yoksa (None, None, None, None) döner.
    """
    profile = _student_profile_with_confirmation_get(student=student)
    if profile is None:
        return None, None, None, None

    student_lang = canonicalize_language(profile.language)
    confirmed_level = get_student_level_status(profile)['confirmed_level']
    allowed_levels = eligible_material_levels(confirmed_level)
    if not student_lang or not allowed_levels:
        return profile, student_lang, [], []

    categories = list(MaterialCategory.objects.all())
    materials = list(
        CourseMaterial.objects.filter(language=student_lang, level__in=allowed_levels)
        .select_related('category')
        .order_by('-created_at', '-id')
    )
    return profile, student_lang, categories, materials


def course_material_for_download_get(*, user, material_id):
    from .services import EducationNotFoundError, EducationPermissionError

    material = CourseMaterial.objects.filter(id=material_id).first()
    if material is None:
        raise EducationNotFoundError('Materyal bulunamadı.')

    if _is_admin(user):
        return material
    if getattr(user, 'user_type', None) == 'INSTRUCTOR':
        inst_lang = get_instructor_language(user)
        if not inst_lang or canonicalize_language(material.language) != inst_lang:
            raise EducationPermissionError('Bu materyale erişim yetkiniz yok.')
        return material
    if getattr(user, 'user_type', None) == 'STUDENT':
        if not student_can_access_material(student=user, material=material):
            raise EducationPermissionError('Bu materyale erişim yetkiniz yok.')
        return material
    raise EducationPermissionError('Bu materyale erişim yetkiniz yok.')


def instructor_task_for_download_get(*, user, task_id):
    from .services import EducationNotFoundError, EducationPermissionError

    task = (
        InstructorTask.objects.select_related('student', 'student__student_profile')
        .filter(id=task_id)
        .first()
    )
    if task is None:
        raise EducationNotFoundError('Görev bulunamadı.')

    if _is_admin(user):
        return task
    if getattr(user, 'user_type', None) == 'INSTRUCTOR':
        if task.instructor_id == user.id:
            return task
        inst_lang = get_instructor_language(user)
        student_lang = get_student_language(task.student)
        if not inst_lang or inst_lang != student_lang:
            raise EducationPermissionError('Bu görev dosyasına erişim yetkiniz yok.')
        return task
    if getattr(user, 'user_type', None) == 'STUDENT':
        if task.student_id != user.id:
            raise EducationPermissionError('Bu görev dosyasına erişim yetkiniz yok.')
        return task
    raise EducationPermissionError('Bu görev dosyasına erişim yetkiniz yok.')


def student_note_get(*, student, material_id):
    from .services import EducationNotFoundError, EducationPermissionError, _parse_positive_int

    parsed_id = _parse_positive_int(material_id, 'material_id')
    material = CourseMaterial.objects.filter(id=parsed_id).first()
    if material is None:
        raise EducationNotFoundError('Materyal bulunamadı.')
    if not student_can_access_material(student=student, material=material):
        raise EducationPermissionError('Bu materyale erişim yetkiniz yok.')
    return StudentNote.objects.filter(student=student, material=material).first()


def instructor_archive_querysets(*, instructor):
    """Eğitmenin yüklediği materyaller ve bireysel görevleri N+1 olmadan döndürür."""
    materials = (
        CourseMaterial.objects.filter(uploaded_by=instructor)
        .select_related('category')
        .order_by('-created_at')
    )
    tasks = (
        InstructorTask.objects.filter(instructor=instructor)
        .select_related('student', 'student__student_profile')
        .order_by('-created_at')
    )
    return materials, tasks


def instructor_students_queryset(*, instructor):
    """Eğitmenin branşındaki öğrenci profillerini select_related('user') ile döndürür."""
    instructor_lang = get_instructor_language(instructor)
    return student_profiles_for_language(canonical_language=instructor_lang)


def student_pending_tasks_queryset(*, student):
    """Öğrenciye atanmış tamamlanmamış eğitmen görevlerini select_related('instructor') ile döndürür."""
    return (
        InstructorTask.objects.filter(student=student, is_completed=False)
        .select_related('instructor')
        .order_by('-created_at')
    )


def student_certificates_queryset(*, student):
    """Öğrencinin sertifikalarını eğitmen bilgisiyle tek sorguda döndürür."""
    return (
        StudentCertificate.objects.filter(student=student)
        .select_related('instructor')
    )


def student_certificate_for_download_get(*, student, certificate_id):
    """Öğrencinin yalnızca kendi sertifikasını indirme yetkisiyle döndürür."""
    return StudentCertificate.objects.filter(id=certificate_id, student=student).first()


def instructor_active_live_class_get(*, instructor):
    return (
        LiveClass.objects.filter(instructor=instructor, is_active=True)
        .order_by('-created_at')
        .first()
    )


def student_active_live_class_get(*, student):
    """
    Öğrencinin dil branşındaki eğitmenlere ait aktif canlı dersi döndürür.
    (canonical_lang, live_class) ikilisi döner.
    """
    student_canonical_lang = get_student_language(student)
    if not student_canonical_lang:
        return None, None

    matching_instructor_ids = instructor_ids_for_language(
        canonical_language=student_canonical_lang,
    )
    active_live = (
        LiveClass.objects.filter(
            instructor_id__in=matching_instructor_ids,
            is_active=True,
        )
        .select_related('instructor')
        .order_by('-created_at')
        .first()
    )
    return student_canonical_lang, active_live
