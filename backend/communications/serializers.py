from rest_framework import serializers

from .models import Announcement


TARGET_ROLE_ALIASES = {
    'all': 'ALL',
    'students': 'STUDENT',
    'student': 'STUDENT',
    'instructors': 'INSTRUCTOR',
    'instructor': 'INSTRUCTOR',
}


class AdminAnnouncementCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    content = serializers.CharField()
    priority = serializers.ChoiceField(
        choices=[choice[0] for choice in Announcement.PRIORITY_CHOICES],
        required=False,
        default='normal',
    )
    target_role = serializers.CharField(required=False, default='ALL')

    def validate_title(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Duyuru başlığı zorunludur.')
        return cleaned

    def validate_content(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Duyuru içeriği zorunludur.')
        return cleaned

    def validate_target_role(self, value):
        normalized = str(value or 'ALL').strip().lower()
        mapped = TARGET_ROLE_ALIASES.get(normalized)
        if not mapped:
            raise serializers.ValidationError('Geçersiz hedef kitle seçimi.')
        return mapped


class AdminAnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    target_role_display = serializers.CharField(source='get_target_role_display', read_only=True)
    created_at_formatted = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            'id',
            'title',
            'content',
            'is_system_wide',
            'target_role',
            'target_role_display',
            'priority',
            'priority_display',
            'author_name',
            'created_at',
            'created_at_formatted',
        ]

    def get_author_name(self, obj):
        if not obj.instructor:
            return 'Sistem Yöneticisi'
        full_name = f'{obj.instructor.first_name} {obj.instructor.last_name}'.strip()
        return full_name or obj.instructor.username

    def get_created_at_formatted(self, obj):
        return obj.created_at.strftime('%d.%m.%Y %H:%M') if obj.created_at else '-'


class InstructorAnnouncementCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    content = serializers.CharField()

    def validate_title(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Başlık zorunludur.')
        return cleaned

    def validate_content(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('İçerik zorunludur.')
        return cleaned


class InstructorAnnouncementSerializer(serializers.ModelSerializer):
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = ['id', 'title', 'content', 'is_system_wide', 'priority', 'target_role', 'created_at']

    def get_created_at(self, obj):
        return obj.created_at.strftime('%d %B %Y - %H:%M') if obj.created_at else '-'


class StudentAnnouncementSerializer(serializers.ModelSerializer):
    instructor_name = serializers.SerializerMethodField()
    is_personal = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            'id',
            'title',
            'content',
            'instructor_name',
            'is_system_wide',
            'is_personal',
            'priority',
            'created_at',
        ]

    def get_instructor_name(self, obj):
        if obj.is_system_wide:
            return 'Sistem Yönetimi'
        if not obj.instructor:
            return 'Eğitmen'
        full_name = f'{obj.instructor.first_name} {obj.instructor.last_name}'.strip()
        return full_name or obj.instructor.username

    def get_is_personal(self, obj):
        return obj.target_student_id is not None

    def get_created_at(self, obj):
        return obj.created_at.strftime('%d %B %Y - %H:%M') if obj.created_at else '-'
