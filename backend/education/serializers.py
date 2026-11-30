from pathlib import Path

from django.urls import reverse
from rest_framework import serializers

from accounts.language_utils import canonicalize_language, get_language_display

from .selectors import get_task_file_kind


def serialize_grouped_course_materials(*, categories, materials, request):
    grouped = {cat.name: [] for cat in categories}
    for mat in materials:
        cat_name = mat.category.name if mat.category else 'Genel'
        if cat_name not in grouped:
            grouped[cat_name] = []
        icon_type = mat.category.icon_type if mat.category else 'pdf'
        grouped[cat_name].append({
            'id': mat.id,
            'title': mat.title,
            'file_url': request.build_absolute_uri(mat.file.url) if mat.file else None,
            'file_size': mat.file_size,
            'material_type': icon_type,
            'icon_type': icon_type,
            'language': mat.language,
            'level': mat.level,
            'created_at': mat.created_at.strftime('%d.%m.%Y'),
        })
    return grouped


def serialize_instructor_archive(*, materials, tasks, request):
    archive = []
    for mat in materials:
        archive.append({
            'id': f'mat_{mat.id}',
            'title': mat.title,
            'type': mat.category.icon_type if mat.category else 'pdf',
            'target': 'Tüm Sınıf',
            'target_language': get_language_display(mat.language),
            'file_url': request.build_absolute_uri(mat.file.url) if mat.file else None,
            'date': mat.created_at.strftime('%d %B %Y'),
            'timestamp': mat.created_at.timestamp(),
        })

    for task in tasks:
        student_lang_display = ''
        profile = getattr(task.student, 'student_profile', None)
        if profile is not None:
            student_lang_display = get_language_display(canonicalize_language(profile.language))

        student_full = f'{task.student.first_name} {task.student.last_name}'
        if student_lang_display:
            student_full += f' - {student_lang_display}'

        archive.append({
            'id': f'task_{task.id}',
            'title': task.title or task.task_type,
            'type': task.task_type,
            'target': student_full,
            'target_language': student_lang_display,
            'file_url': request.build_absolute_uri(task.file.url) if task.file else None,
            'date': task.created_at.strftime('%d %B %Y'),
            'timestamp': task.created_at.timestamp(),
        })

    archive.sort(key=lambda item: item['timestamp'], reverse=True)
    return archive


class InstructorStudentSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='user.id', read_only=True)
    full_name = serializers.SerializerMethodField()
    language = serializers.SerializerMethodField()
    level = serializers.CharField(read_only=True)

    def get_full_name(self, obj):
        return f'{obj.user.first_name} {obj.user.last_name}'

    def get_language(self, obj):
        return get_language_display(canonicalize_language(obj.language))


class StudentTaskSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    instructor_name = serializers.SerializerMethodField()
    instructor_email = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    task_type = serializers.SerializerMethodField()
    message = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    file_kind = serializers.SerializerMethodField()
    is_completed = serializers.BooleanField(read_only=True)
    created_at = serializers.SerializerMethodField()

    def get_instructor_name(self, obj):
        if obj.instructor:
            return f'{obj.instructor.first_name} {obj.instructor.last_name} Hoca'
        return 'Eğitmen'

    def get_instructor_email(self, obj):
        return obj.instructor.email if obj.instructor else None

    def get_title(self, obj):
        if obj.title:
            return obj.title
        if obj.message and len(obj.message) > 30:
            return obj.message[:30] + '...'
        if obj.message:
            return obj.message
        return 'İsimsiz Görev'

    def get_task_type(self, obj):
        return (obj.task_type or 'pdf').strip().lower()

    def get_message(self, obj):
        return obj.message or ''

    def get_file_url(self, obj):
        if not obj.file:
            return None
        request = self.context.get('request')
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url

    def get_file_name(self, obj):
        return Path(obj.file.name).name if obj.file else None

    def get_file_kind(self, obj):
        file_name = self.get_file_name(obj)
        return get_task_file_kind(file_name)

    def get_created_at(self, obj):
        return obj.created_at.strftime('%d %B %Y')


class StudentCertificateSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    level = serializers.CharField(read_only=True)
    created_at = serializers.SerializerMethodField()
    instructor_name = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    def get_created_at(self, obj):
        return obj.created_at.isoformat()

    def get_instructor_name(self, obj):
        return (
            f'{obj.instructor.first_name} {obj.instructor.last_name}'.strip()
            or obj.instructor.username
        )

    def get_download_url(self, obj):
        request = self.context.get('request')
        url = reverse('student-certificate-download', kwargs={'certificate_id': obj.id})
        return request.build_absolute_uri(url) if request else url
