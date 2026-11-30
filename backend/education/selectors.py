from pathlib import Path

from accounts.language_utils import (
    canonicalize_language,
    get_instructor_language,
    get_student_language,
)
from accounts.selectors import (
    instructor_ids_for_language,
    student_profile_get,
    student_profiles_for_language,
)

from .models import (
    CourseMaterial,
    InstructorTask,
    LiveClass,
    MaterialCategory,
    StudentCertificate,
    StudentNote,
)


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


def course_materials_for_student(*, student):
    """
    Öğrencinin diline ait ders materyallerini kategori bilgisiyle tek geçişte döndürür.
    Profil yoksa (None, None, None, None) döner.
    """
    profile = student_profile_get(user=student)
    if profile is None:
        return None, None, None, None

    student_lang = canonicalize_language(profile.language)
    categories = list(MaterialCategory.objects.all())
    if student_lang:
        materials = list(
            CourseMaterial.objects.filter(language__icontains=student_lang)
            .select_related('category')
        )
    else:
        materials = []

    return profile, student_lang, categories, materials


def student_note_get(*, student, material_id):
    return StudentNote.objects.filter(student=student, material_id=material_id).first()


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
