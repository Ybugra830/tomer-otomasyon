import os

from rest_framework import serializers

from accounts.language_utils import get_language_display
from accounts.models import CustomUser, InstructorProfile, StudentProfile
from accounts.selectors import APPROVAL_STATUS_LABELS, resolve_student_approval_status


ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png'}
MAX_IDENTITY_DOCUMENT_SIZE = 5 * 1024 * 1024  # 5 MB


class StudentRegisterSerializer(serializers.Serializer):
    identityNo = serializers.CharField(max_length=150)
    firstName = serializers.CharField(max_length=150)
    lastName = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=6, max_length=128)
    email = serializers.EmailField(required=False, allow_blank=True, default='')
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    language = serializers.CharField(max_length=50, required=False, allow_blank=True, default='Türkçe')
    level = serializers.CharField(max_length=10, required=False, allow_blank=True, default='A1')
    identify_document = serializers.FileField(required=False, allow_null=True)

    def validate_identityNo(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('TC/Pasaport No alanı zorunludur.')
        return cleaned

    def validate_firstName(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Ad alanı zorunludur.')
        return cleaned

    def validate_lastName(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Soyad alanı zorunludur.')
        return cleaned

    def validate_password(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Şifre alanı zorunludur.')
        return cleaned

    def validate_email(self, value):
        return str(value or '').strip()

    def validate_phone(self, value):
        return str(value or '').strip()

    def validate_language(self, value):
        cleaned = str(value or '').strip()
        return cleaned or 'Türkçe'

    def validate_level(self, value):
        cleaned = str(value or '').strip()
        return cleaned or 'A1'

    def validate_identify_document(self, value):
        if value is None:
            return None
        ext = os.path.splitext(getattr(value, 'name', '') or '')[1].lower()
        if ext not in ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS:
            raise serializers.ValidationError(
                'Yalnızca PDF, JPG, JPEG ve PNG uzantılı kimlik belgeleri yüklenebilir.'
            )
        if getattr(value, 'size', 0) > MAX_IDENTITY_DOCUMENT_SIZE:
            raise serializers.ValidationError(
                'Kimlik belgesi boyutu en fazla 5 MB olabilir.'
            )
        return value


class StudentProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentProfile
        fields = [
            'id', 'application_type', 'education_mode', 'language', 'level', 'branch',
            'identity_type', 'nationality', 'identity_no', 'father_name', 'mother_name',
            'place_of_birth', 'date_of_birth', 'phone', 'phone_secondary', 'email_address',
            'additional_notes', 'discount_status', 'is_approved', 'approval_status',
        ]


class StudentUserSerializer(serializers.ModelSerializer):
    profile = StudentProfileSerializer(source='student_profile', read_only=True)

    class Meta:
        model = CustomUser
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email',
            'user_type', 'is_first_login', 'must_change_password', 'profile',
        ]


class AdminStudentListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    ad_soyad = serializers.SerializerMethodField()
    tc = serializers.CharField(source='username', read_only=True)
    email = serializers.EmailField(read_only=True)
    basvuru_turu = serializers.SerializerMethodField()
    dil = serializers.SerializerMethodField()
    seviye = serializers.SerializerMethodField()
    durum = serializers.SerializerMethodField()
    durum_code = serializers.SerializerMethodField()
    is_active = serializers.BooleanField(read_only=True)
    kayit_tarihi = serializers.SerializerMethodField()
    kimlik_dosyasi_url = serializers.SerializerMethodField()

    def _get_profile(self, obj):
        return getattr(obj, 'student_profile', None)

    def get_ad_soyad(self, obj):
        full_name = f'{obj.first_name} {obj.last_name}'.strip()
        return full_name or obj.username

    def get_basvuru_turu(self, obj):
        profile = self._get_profile(obj)
        if profile and profile.application_type:
            return profile.get_application_type_display()
        return 'Genel Başvuru'

    def get_dil(self, obj):
        profile = self._get_profile(obj)
        if profile and profile.language:
            return get_language_display(profile.language)
        return 'Belirtilmedi'

    def get_seviye(self, obj):
        profile = self._get_profile(obj)
        return profile.level if profile and profile.level else '-'

    def get_durum_code(self, obj):
        profile = self._get_profile(obj)
        return resolve_student_approval_status(obj, profile)

    def get_durum(self, obj):
        code = self.get_durum_code(obj)
        return APPROVAL_STATUS_LABELS.get(code, code)

    def get_kayit_tarihi(self, obj):
        return obj.date_joined.strftime('%d.%m.%Y %H:%M') if obj.date_joined else '-'

    def get_kimlik_dosyasi_url(self, obj):
        profile = self._get_profile(obj)
        request = self.context.get('request')
        if profile and profile.identity_document and profile.identity_document.name:
            if request is not None:
                return request.build_absolute_uri(profile.identity_document.url)
            return profile.identity_document.url
        return None


class AdminStudentReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['approve', 'reject'])


class InstructorCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    sicil_no = serializers.CharField(max_length=50)
    department = serializers.ChoiceField(
        choices=[choice[0] for choice in InstructorProfile.DEPARTMENT_CHOICES]
    )

    def validate(self, attrs):
        for field in ('first_name', 'last_name', 'username', 'email', 'sicil_no', 'department'):
            attrs[field] = str(attrs[field]).strip()
            if not attrs[field]:
                raise serializers.ValidationError({field: 'Bu alan boş bırakılamaz.'})
        return attrs


class InstructorUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(required=False)
    sicil_no = serializers.CharField(max_length=50, required=False)
    department = serializers.ChoiceField(
        choices=[choice[0] for choice in InstructorProfile.DEPARTMENT_CHOICES],
        required=False,
    )
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError('Güncellenecek en az bir alan gönderilmelidir.')
        for field in ('first_name', 'last_name', 'email', 'sicil_no', 'department'):
            if field in attrs:
                attrs[field] = str(attrs[field]).strip()
                if not attrs[field]:
                    raise serializers.ValidationError({field: 'Bu alan boş bırakılamaz.'})
        return attrs


class InstructorListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    full_name = serializers.SerializerMethodField()
    email = serializers.EmailField(read_only=True)
    sicil_no = serializers.CharField(source='instructor_profile.sicil_no', read_only=True)
    department = serializers.CharField(source='instructor_profile.department', read_only=True)
    department_display = serializers.SerializerMethodField()
    is_active = serializers.BooleanField(read_only=True)
    must_change_password = serializers.BooleanField(read_only=True)

    def get_full_name(self, obj):
        return f'{obj.first_name} {obj.last_name}'.strip() or obj.username

    def get_department_display(self, obj):
        profile = getattr(obj, 'instructor_profile', None)
        if not profile:
            return ''
        return dict(InstructorProfile.DEPARTMENT_CHOICES).get(profile.department, profile.department)
