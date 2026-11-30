import secrets
import string

from django.db import IntegrityError, transaction

from analytics.services import experiment_event_log_create

from .models import CustomUser, InstructorProfile, StudentProfile
from .selectors import (
    admin_student_detail_get,
    instructor_get_by_id,
    instructor_has_related_records,
)


class AccountServiceError(Exception):
    """Accounts servis katmanı taban hatası."""

    status_code = 400


class AccountNotFoundError(AccountServiceError):
    status_code = 404


class AccountConflictError(AccountServiceError):
    status_code = 400


_TEMP_PASSWORD_SYMBOLS = '!@#$%&*?'
_TEMP_PASSWORD_UPPER = string.ascii_uppercase
_TEMP_PASSWORD_LOWER = string.ascii_lowercase
_TEMP_PASSWORD_DIGITS = string.digits


def generate_temporary_password(length=12):
    """
    secrets modülüyle kriptografik olarak güvenli, en az 12 karakterli
    büyük/küçük harf, rakam ve özel karakter içeren tek seferlik geçici şifre üretir.
    """
    effective_length = max(12, int(length))
    chars = [
        secrets.choice(_TEMP_PASSWORD_UPPER),
        secrets.choice(_TEMP_PASSWORD_UPPER),
        secrets.choice(_TEMP_PASSWORD_LOWER),
        secrets.choice(_TEMP_PASSWORD_LOWER),
        secrets.choice(_TEMP_PASSWORD_DIGITS),
        secrets.choice(_TEMP_PASSWORD_DIGITS),
        secrets.choice(_TEMP_PASSWORD_SYMBOLS),
        secrets.choice(_TEMP_PASSWORD_SYMBOLS),
    ]
    alphabet = _TEMP_PASSWORD_UPPER + _TEMP_PASSWORD_LOWER + _TEMP_PASSWORD_DIGITS + _TEMP_PASSWORD_SYMBOLS
    chars.extend(secrets.choice(alphabet) for _ in range(effective_length - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return ''.join(chars)


@transaction.atomic
def student_register(
    *,
    identity_no,
    first_name,
    last_name,
    password,
    email='',
    phone='',
    language='Türkçe',
    level='A1',
    identity_document=None,
):
    """
    G1: Yeni aday öğrenci kaydını atomik olarak oluşturur.
    Başlangıç durumu approval_status='BEKLIYOR', is_approved=False, is_active=False olarak kaydedilir
    ve TÜBİTAK 2209-A olay günlüğüne (G1) yazılır.
    """
    if CustomUser.objects.filter(username=identity_no).exists():
        raise AccountConflictError('Bu kimlik numarası ile daha önce kayıt oluşturulmuş.')

    try:
        user = CustomUser(
            username=identity_no,
            first_name=first_name,
            last_name=last_name,
            email=email,
            user_type='STUDENT',
            is_active=False,
        )
        user.set_password(password)
        user.save()
    except IntegrityError as exc:
        raise AccountConflictError('Bu kimlik numarası ile daha önce kayıt oluşturulmuş.') from exc

    profile, _created = StudentProfile.objects.get_or_create(user=user)
    profile.language = language or 'Türkçe'
    profile.level = level or 'A1'
    profile.identity_no = identity_no
    profile.phone = phone
    profile.email_address = email
    profile.is_approved = False
    profile.approval_status = 'BEKLIYOR'
    if identity_document is not None:
        profile.identity_document = identity_document
    profile.save()

    experiment_event_log_create(
        action_type='STUDENT_REGISTER',
        task_code='G1',
        actor=user,
        target_type='Student',
        target_id=str(user.id),
        is_success=True,
        metadata={
            'student_username': user.username,
            'language': profile.language,
            'level': profile.level,
            'approval_status': 'BEKLIYOR',
        },
        apply_duration_cap=False,
    )
    return user, profile


@transaction.atomic
def student_application_review(*, admin_user, identifier, action):
    """
    Admin tarafından öğrenci başvurusunu onaylar veya reddeder.
    Reddetme işlemi kullanıcıyı silmek yerine approval_status='REDDEDILDI' ve is_active=False olarak kaydeder.
    """
    user = admin_student_detail_get(identifier=identifier)
    if user is None:
        raise AccountNotFoundError('Öğrenci bulunamadı.')

    profile = getattr(user, 'student_profile', None)
    if profile is None:
        profile, _created = StudentProfile.objects.get_or_create(user=user)
        user.student_profile = profile

    if action == 'approve':
        profile.is_approved = True
        profile.approval_status = 'ONAYLANDI'
        profile.save(update_fields=['is_approved', 'approval_status'])
        user.is_active = True
        user.save(update_fields=['is_active'])

        experiment_event_log_create(
            action_type='ADMIN_STUDENT_APPROVE',
            task_code='ADMIN',
            actor=admin_user,
            target_type='Student',
            target_id=str(user.id),
            is_success=True,
            metadata={'student_username': user.username, 'approval_status': 'ONAYLANDI'},
            apply_duration_cap=False,
        )
        return user, 'Öğrenci kaydı başarıyla onaylandı.'

    if action == 'reject':
        profile.is_approved = False
        profile.approval_status = 'REDDEDILDI'
        profile.save(update_fields=['is_approved', 'approval_status'])
        user.is_active = False
        user.save(update_fields=['is_active'])

        experiment_event_log_create(
            action_type='ADMIN_STUDENT_REJECT',
            task_code='ADMIN',
            actor=admin_user,
            target_type='Student',
            target_id=str(user.id),
            is_success=True,
            metadata={'student_username': user.username, 'approval_status': 'REDDEDILDI'},
            apply_duration_cap=False,
        )
        return user, 'Öğrenci kaydı reddedildi.'

    raise AccountServiceError('Geçersiz işlem.')


@transaction.atomic
def instructor_create(
    *,
    admin_user,
    first_name,
    last_name,
    username,
    email,
    sicil_no,
    department,
):
    """
    Yeni eğitmen oluşturur; TC/kimlik numarası yerine secrets ile üretilen
    rastgele güçlü geçici şifre atar ve must_change_password=True işaretler.
    """
    if CustomUser.objects.filter(username=username).exists():
        raise AccountConflictError('Bu TC Kimlik No ile daha önce kayıt oluşturulmuş.')
    if CustomUser.objects.filter(email__iexact=email).exists():
        raise AccountConflictError('Bu E-Posta adresi ile daha önce kayıt oluşturulmuş.')
    if InstructorProfile.objects.filter(sicil_no=sicil_no).exists():
        raise AccountConflictError('Bu Sicil No ile daha önce kayıt oluşturulmuş.')

    temporary_password = generate_temporary_password()

    try:
        user = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=temporary_password,
            first_name=first_name,
            last_name=last_name,
            user_type='INSTRUCTOR',
            is_active=True,
            is_first_login=True,
            must_change_password=True,
        )
        profile, _created = InstructorProfile.objects.get_or_create(user=user)
        profile.sicil_no = sicil_no
        profile.department = department
        profile.save(update_fields=['sicil_no', 'department'])
    except IntegrityError as exc:
        raise AccountConflictError(
            'Bu TC Kimlik No, E-Posta veya Sicil No numarasıyla daha önce kayıt oluşturulmuş.'
        ) from exc

    experiment_event_log_create(
        action_type='ADMIN_INSTRUCTOR_CREATE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Instructor',
        target_id=str(user.id),
        is_success=True,
        metadata={'department': department, 'sicil_no': sicil_no},
        apply_duration_cap=False,
    )
    user.refresh_from_db()
    return user, temporary_password


@transaction.atomic
def instructor_update(
    *,
    admin_user,
    instructor_id,
    first_name=None,
    last_name=None,
    email=None,
    department=None,
    sicil_no=None,
    is_active=None,
):
    """Eğitmen temel bilgilerini ve dil/branş alanını günceller."""
    user = instructor_get_by_id(instructor_id=instructor_id)
    if user is None:
        raise AccountNotFoundError('Eğitmen bulunamadı.')

    profile = getattr(user, 'instructor_profile', None)
    if profile is None:
        profile, _created = InstructorProfile.objects.get_or_create(
            user=user,
            defaults={'sicil_no': f'SICIL_{user.id}', 'department': 'diger'},
        )
        user.instructor_profile = profile

    user_fields = []
    profile_fields = []

    if first_name is not None:
        user.first_name = first_name
        user_fields.append('first_name')
    if last_name is not None:
        user.last_name = last_name
        user_fields.append('last_name')
    if email is not None:
        if CustomUser.objects.filter(email__iexact=email).exclude(id=user.id).exists():
            raise AccountConflictError('Bu E-Posta adresi başka bir kullanıcıya ait.')
        user.email = email
        user_fields.append('email')
    if is_active is not None:
        user.is_active = bool(is_active)
        user_fields.append('is_active')

    if department is not None:
        profile.department = department
        profile_fields.append('department')
    if sicil_no is not None:
        if InstructorProfile.objects.filter(sicil_no=sicil_no).exclude(user_id=user.id).exists():
            raise AccountConflictError('Bu Sicil No başka bir eğitmene ait.')
        profile.sicil_no = sicil_no
        profile_fields.append('sicil_no')

    try:
        if user_fields:
            user.save(update_fields=user_fields)
        if profile_fields:
            profile.save(update_fields=profile_fields)
    except IntegrityError as exc:
        raise AccountConflictError('Güncelleme sırasında benzersizlik kuralı ihlal edildi.') from exc

    experiment_event_log_create(
        action_type='ADMIN_INSTRUCTOR_UPDATE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Instructor',
        target_id=str(user.id),
        is_success=True,
        metadata={
            'updated_fields': user_fields + profile_fields,
            'department': profile.department,
            'is_active': user.is_active,
        },
        apply_duration_cap=False,
    )

    return instructor_get_by_id(instructor_id=user.id)


@transaction.atomic
def instructor_deactivate(*, admin_user, instructor_id):
    """Eğitmeni pasife alır (is_active=False)."""
    user = instructor_get_by_id(instructor_id=instructor_id)
    if user is None:
        raise AccountNotFoundError('Eğitmen bulunamadı.')

    user.is_active = False
    user.save(update_fields=['is_active'])

    experiment_event_log_create(
        action_type='ADMIN_INSTRUCTOR_DEACTIVATE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Instructor',
        target_id=str(user.id),
        is_success=True,
        metadata={'is_active': False},
        apply_duration_cap=False,
    )
    return instructor_get_by_id(instructor_id=user.id)


@transaction.atomic
def instructor_delete(*, admin_user, instructor_id, hard_delete=False):
    """
    Eğitmeni pasife alır veya güvenli koşullar sağlanıyorsa kalıcı olarak siler.
    İlişkili akademik kayıt (duyuru/materyal/sınav vb.) varsa silmek yerine pasife alır.
    """
    if not hard_delete:
        instructor = instructor_deactivate(admin_user=admin_user, instructor_id=instructor_id)
        return {
            'deleted': False,
            'deactivated': True,
            'reason': 'deactivated',
            'instructor': instructor,
        }

    user = instructor_get_by_id(instructor_id=instructor_id)
    if user is None:
        raise AccountNotFoundError('Eğitmen bulunamadı.')

    if instructor_has_related_records(instructor_user=user):
        instructor = instructor_deactivate(admin_user=admin_user, instructor_id=instructor_id)
        return {
            'deleted': False,
            'deactivated': True,
            'reason': 'related_records',
            'instructor': instructor,
        }

    target_id = str(user.id)
    user.delete()

    experiment_event_log_create(
        action_type='ADMIN_INSTRUCTOR_DELETE',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Instructor',
        target_id=target_id,
        is_success=True,
        metadata={'hard_delete': True},
        apply_duration_cap=False,
    )
    return {
        'deleted': True,
        'deactivated': False,
        'reason': 'deleted',
        'instructor_id': int(target_id),
    }


@transaction.atomic
def user_force_password_change(*, user, new_password):
    """Zorunlu şifre değişikliğini tamamlar ve ilk giriş bayraklarını temizler."""
    if not new_password or len(str(new_password).strip()) < 6:
        raise AccountServiceError('Yeni şifre en az 6 karakter olmalıdır.')

    user.set_password(new_password)
    user.is_first_login = False
    user.must_change_password = False
    user.save(update_fields=['password', 'is_first_login', 'must_change_password'])
    return user


VALID_STUDENT_LEVELS = {key for key, _label in StudentProfile.LEVEL_CHOICES}


@transaction.atomic
def student_level_update(*, student, new_level, create_if_missing=False, lock_row=True):
    """
    StudentProfile.level alanı için tek yetkili yazma servisidir.
    Diğer modüller (ör. exams) StudentProfile tablosuna doğrudan yazmak yerine bu servisi çağırır.
    """
    normalized_level = str(new_level or '').strip().upper()
    if normalized_level not in VALID_STUDENT_LEVELS:
        raise AccountServiceError('Geçerli bir seviye (A1-C2) sağlanmalıdır.')

    queryset = StudentProfile.objects.filter(user=student)
    if lock_row:
        queryset = queryset.select_for_update()

    profile = queryset.first()
    if profile is None:
        if not create_if_missing:
            raise AccountNotFoundError('Öğrenci profili bulunamadı.')
        profile, _created = StudentProfile.objects.get_or_create(user=student)

    previous_level = profile.level
    profile.level = normalized_level
    profile.save(update_fields=['level'])
    return profile, previous_level
