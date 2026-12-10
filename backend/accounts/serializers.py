import os

from django.urls import reverse
from rest_framework import serializers

from accounts.language_utils import canonicalize_language, get_language_display
from accounts.models import CustomUser, InstructorProfile, StudentProfile
from accounts.selectors import APPROVAL_STATUS_LABELS, resolve_student_approval_status
from accounts.validators import (
    validate_password_policy,
    validate_phone_number,
    validate_tc_identity_no,
)
from tomer_core.datetime_utils import format_tr_datetime


ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png'}
MAX_IDENTITY_DOCUMENT_SIZE = 5 * 1024 * 1024  # 5 MB
SUPPORTED_STUDENT_LANGUAGES = {'turkce', 'ingilizce', 'almanca'}
VALID_CEFR_LEVELS = {key for key, _label in StudentProfile.LEVEL_CHOICES}


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={
            'required': 'Çıkış işlemi için refresh token zorunludur.',
            'blank': 'Çıkış işlemi için refresh token boş olamaz.',
        },
    )


class StudentRegisterSerializer(serializers.Serializer):
    identityNo = serializers.CharField(max_length=150)
    firstName = serializers.CharField(max_length=150)
    lastName = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    email = serializers.EmailField(required=False, allow_blank=True, default='')
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    language = serializers.CharField(max_length=50, required=False, allow_blank=True, default='turkce')
    level = serializers.CharField(max_length=10, required=False, allow_blank=True, default='A1')
    identify_document = serializers.FileField(required=False, allow_null=True)
    started_at = serializers.DateTimeField(required=False, allow_null=True)
    participant_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    condition = serializers.ChoiceField(choices=['A', 'B'], required=False, default='B')
    task_set = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')

    def validate_identityNo(self, value):
        try:
            return validate_tc_identity_no(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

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
        try:
            return validate_password_policy(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_email(self, value):
        return str(value or '').strip()

    def validate_phone(self, value):
        try:
            return validate_phone_number(value, required=False)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_language(self, value):
        cleaned = str(value or '').strip()
        if not cleaned:
            return 'turkce'
        canonical = canonicalize_language(cleaned)
        if canonical not in SUPPORTED_STUDENT_LANGUAGES:
            raise serializers.ValidationError('Geçerli bir dil seçiniz (turkce, ingilizce, almanca).')
        return canonical

    def validate_level(self, value):
        cleaned = str(value or '').strip().upper()
        if not cleaned:
            return 'A1'
        if cleaned not in VALID_CEFR_LEVELS:
            raise serializers.ValidationError('Geçerli bir seviye seçiniz (A1, A2, B1, B2, C1, C2).')
        return cleaned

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


def _validate_student_document_file(value, label='Belge'):
    if value is None:
        return None
    ext = os.path.splitext(getattr(value, 'name', '') or '')[1].lower()
    if ext not in ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS:
        raise serializers.ValidationError(
            f'Yalnızca PDF, JPG, JPEG ve PNG uzantılı {label.lower()} yüklenebilir.'
        )
    if getattr(value, 'size', 0) > MAX_IDENTITY_DOCUMENT_SIZE:
        raise serializers.ValidationError(
            f'{label} boyutu en fazla 5 MB olabilir.'
        )
    return value


class StudentProfileUpdateSerializer(serializers.Serializer):
    father_name = serializers.CharField(max_length=50, required=False, allow_blank=True)
    mother_name = serializers.CharField(max_length=50, required=False, allow_blank=True)
    place_of_birth = serializers.CharField(max_length=100, required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)
    nationality = serializers.CharField(max_length=50, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    phone_secondary = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email_address = serializers.EmailField(required=False, allow_blank=True)
    identity_type = serializers.ChoiceField(
        choices=[choice[0] for choice in StudentProfile.IDENTITY_TYPE_CHOICES],
        required=False,
        allow_blank=True,
    )
    identity_document = serializers.FileField(required=False, allow_null=True)
    discount_document = serializers.FileField(required=False, allow_null=True)

    def validate_date_of_birth(self, value):
        if value in ('', 'null', 'undefined'):
            return None
        return value

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if mutable.get('date_of_birth') in ('', 'null', 'undefined'):
            mutable['date_of_birth'] = None
        if mutable.get('identity_type') == '':
            mutable.pop('identity_type', None)
        return super().to_internal_value(mutable)

    def validate_phone(self, value):
        try:
            return validate_phone_number(value, required=False)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_phone_secondary(self, value):
        try:
            return validate_phone_number(value, required=False)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_identity_document(self, value):
        return _validate_student_document_file(value, label='Kimlik belgesi')

    def validate_discount_document(self, value):
        return _validate_student_document_file(value, label='İndirim belgesi')


class ForcePasswordChangeSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, allow_blank=False, trim_whitespace=False)

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data or {})
        if not mutable.get('new_password') and mutable.get('password'):
            mutable['new_password'] = mutable['password']
        return super().to_internal_value(mutable)

    def validate_new_password(self, value):
        try:
            return validate_password_policy(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc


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
        return format_tr_datetime(obj.date_joined)

    def get_kimlik_dosyasi_url(self, obj):
        profile = self._get_profile(obj)
        request = self.context.get('request')
        if profile and profile.identity_document and profile.identity_document.name:
            dl_url = reverse(
                'student-document-download',
                kwargs={'student_id': obj.id, 'doc_type': 'identity'},
            )
            if request is not None:
                return request.build_absolute_uri(dl_url)
            return dl_url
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
