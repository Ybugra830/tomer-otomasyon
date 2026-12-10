import logging
import secrets
import string

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from analytics.services import experiment_event_log_create

from .models import CustomUser, InstructorProfile, StudentProfile
from .selectors import (
    admin_student_detail_get,
    instructor_get_by_id,
    student_user_with_profile_get,
)
from .validators import validate_password_policy


logger = logging.getLogger(__name__)


class AccountServiceError(Exception):
    """Accounts servis katmanı taban hatası."""

    status_code = 400


class AccountPermissionError(AccountServiceError):
    status_code = 403


class AccountNotFoundError(AccountServiceError):
    status_code = 404


class AccountConflictError(AccountServiceError):
    status_code = 400


def _schedule_storage_deletions(files_to_delete):
    """Commit sonrası fiziksel/storage dosyalarını güvenli biçimde siler."""
    unique_files = []
    seen = set()
    for storage, file_name in files_to_delete:
        if not storage or not file_name:
            continue
        key = (id(storage), str(file_name))
        if key in seen:
            continue
        seen.add(key)
        unique_files.append((storage, str(file_name)))

    if not unique_files:
        return

    def _delete_files():
        for storage, file_name in unique_files:
            try:
                storage.delete(file_name)
            except (FileNotFoundError, OSError):
                pass
            except Exception:
                logger.warning('Dosya silinemedi: %s', file_name, exc_info=True)

    transaction.on_commit(_delete_files)


def user_logout(*, user, refresh_token):
    """
    Oturumu sonlandırır: verilen SimpleJWT refresh token'ın kullanıcıya ait olduğunu
    doğrular ve sunucu tarafında blacklist'e ekleyerek kalıcı olarak iptal eder.
    """
    raw_token = str(refresh_token or '').strip()
    if not raw_token:
        raise AccountServiceError('Çıkış işlemi için refresh token zorunludur.')

    try:
        token = RefreshToken(raw_token)
    except TokenError as exc:
        raise AccountServiceError('Geçersiz veya süresi dolmuş refresh token.') from exc

    token_user_id = token.get('user_id')
    if token_user_id is not None and str(token_user_id) != str(user.id):
        raise AccountPermissionError('Yalnızca kendi oturumunuza ait refresh token iptal edilebilir.')

    try:
        token.blacklist()
    except TokenError as exc:
        raise AccountServiceError('Refresh token iptal edilemedi veya daha önce iptal edilmiş.') from exc

    return True


@transaction.atomic
def user_hard_delete(*, admin_user, target_user):
    """
    Süper Admin tarafından bir öğrenci veya eğitmeni ve ona bağlı tüm kayıtları
    (profil, sınavlar, atamalar, cevaplar, sonuçlar, değerlendirmeler, görevler,
    sertifikalar, kişisel/branş duyuruları, olay günlükleri, JWT tokenları ve
    yüklenen dosyalar transaction.on_commit ile) veritabanından kalıcı olarak siler.
    """
    if target_user is None:
        raise AccountNotFoundError('Kullanıcı bulunamadı.')
    if admin_user is not None and target_user.id == admin_user.id:
        raise AccountServiceError('Kendi yönetici hesabınızı silemezsiniz.')
    if target_user.is_superuser or target_user.is_staff or target_user.user_type == 'ADMIN':
        raise AccountPermissionError('Yönetici hesapları bu işlemle silinemez.')

    files_to_delete = []
    legacy_identifiers = [target_user.username]

    profile = StudentProfile.objects.filter(user=target_user).first()
    if profile is not None:
        if profile.identity_no:
            legacy_identifiers.append(profile.identity_no)
        if profile.identity_document and profile.identity_document.name:
            files_to_delete.append((profile.identity_document.storage, profile.identity_document.name))
        if profile.discount_document and profile.discount_document.name:
            files_to_delete.append((profile.discount_document.storage, profile.discount_document.name))

    # Modüler Monolit sınırları: her modül yalnızca kendi kayıtlarını siler
    # (döngüsel importu önlemek için modül temizlik servisleri yerel olarak içe aktarılır)
    from analytics.services import purge_user_experiment_logs
    from api.services import purge_legacy_candidate_records
    from communications.services import purge_user_communication_records
    from education.services import purge_user_education_records
    from exams.services.cleanup import purge_user_exam_records

    files_to_delete.extend(purge_user_exam_records(user=target_user))
    files_to_delete.extend(purge_user_education_records(user=target_user))
    files_to_delete.extend(purge_user_communication_records(user=target_user))
    files_to_delete.extend(purge_user_experiment_logs(user=target_user))
    if target_user.user_type == 'STUDENT':
        files_to_delete.extend(purge_legacy_candidate_records(identifiers=legacy_identifiers))

    OutstandingToken.objects.filter(user=target_user).delete()

    deleted_id = target_user.id
    deleted_username = target_user.username
    target_user.delete()

    _schedule_storage_deletions(files_to_delete)

    return {
        'deleted': True,
        'user_id': deleted_id,
        'username': deleted_username,
        'scheduled_files_count': len(files_to_delete),
    }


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
    language='turkce',
    level='A1',
    identity_document=None,
    started_at=None,
    participant_code='',
    condition='B',
    task_set='',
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
    profile.language = language or 'turkce'
    resolved_level = str(level or 'A1').strip().upper()
    profile.level = resolved_level
    profile.estimated_level = resolved_level
    profile.confirmed_level = None
    profile.identity_no = identity_no
    profile.phone = phone
    profile.email_address = email
    profile.is_approved = False
    profile.approval_status = 'BEKLIYOR'
    if identity_document is not None:
        profile.identity_document = identity_document
    profile.save()

    now = timezone.now()
    resolved_started_at = started_at if (started_at and started_at <= now) else now

    experiment_event_log_create(
        action_type='STUDENT_REGISTER',
        task_code='G1',
        actor=user,
        participant_code=participant_code,
        condition=condition or 'B',
        task_set=task_set,
        target_type='Student',
        target_id=str(user.id),
        started_at=resolved_started_at,
        finished_at=now,
        is_success=True,
        metadata={
            'student_username': user.username,
            'language': profile.language,
            'level': profile.level,
            'approval_status': 'BEKLIYOR',
        },
        apply_duration_cap=bool(started_at),
    )
    return user, profile


@transaction.atomic
def student_application_review(*, admin_user, identifier, action):
    """
    Admin tarafından öğrenci başvurusunu onaylar veya kalıcı olarak reddeder (hard delete).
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
        user_hard_delete(admin_user=admin_user, target_user=user)
        return None, 'Öğrenci başvurusu reddedildi ve tüm kayıtları veritabanından kalıcı olarak silindi.'

    raise AccountServiceError('Geçersiz işlem.')


@transaction.atomic
def student_delete(*, admin_user, student_id):
    """Süper Admin tarafından öğrenciyi ve ilişkili tüm kayıt/dosyalarını kalıcı siler."""
    user = student_user_with_profile_get(student_id=student_id)
    if user is None:
        raise AccountNotFoundError('Öğrenci bulunamadı.')
    return user_hard_delete(admin_user=admin_user, target_user=user)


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
    hard_delete=False iken eğitmeni pasife alır;
    hard_delete=True iken eğitmeni ve ona bağlı tüm kayıt/dosyaları kalıcı olarak siler.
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

    result = user_hard_delete(admin_user=admin_user, target_user=user)
    return {
        'deleted': True,
        'deactivated': False,
        'reason': 'deleted',
        'instructor_id': result['user_id'],
    }


@transaction.atomic
def instructor_reset_password(*, admin_user, instructor_id):
    """
    Admin tarafından şifresini unutan eğitmen için yeni tek seferlik güçlü geçici şifre
    üretir, must_change_password=True işaretler ve eski oturum refresh tokenlarını iptal eder.
    """
    user = instructor_get_by_id(instructor_id=instructor_id)
    if user is None:
        raise AccountNotFoundError('Eğitmen bulunamadı.')

    temporary_password = generate_temporary_password()
    user.set_password(temporary_password)
    user.is_first_login = True
    user.must_change_password = True
    user.save(update_fields=['password', 'is_first_login', 'must_change_password'])

    OutstandingToken.objects.filter(user=user).delete()

    experiment_event_log_create(
        action_type='ADMIN_INSTRUCTOR_RESET_PASSWORD',
        task_code='ADMIN',
        actor=admin_user,
        target_type='Instructor',
        target_id=str(user.id),
        is_success=True,
        metadata={'must_change_password': True},
        apply_duration_cap=False,
    )
    user.refresh_from_db()
    return user, temporary_password


@transaction.atomic
def user_force_password_change(*, user, new_password):
    """Zorunlu şifre değişikliğini tamamlar ve ilk giriş bayraklarını temizler."""
    try:
        validated_password = validate_password_policy(new_password)
    except ValueError as exc:
        raise AccountServiceError(str(exc)) from exc

    user.set_password(validated_password)
    user.is_first_login = False
    user.must_change_password = False
    user.save(update_fields=['password', 'is_first_login', 'must_change_password'])
    return user


VALID_STUDENT_LEVELS = {key for key, _label in StudentProfile.LEVEL_CHOICES}


@transaction.atomic
def student_level_update(*, student, new_level, create_if_missing=False, lock_row=True, confirm=True):
    """
    StudentProfile.level ve kesinleşmiş seviye alanları için tek yetkili yazma servisidir.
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
    update_fields = ['level']

    existing_estimate = str(profile.estimated_level or '').strip().upper()
    existing_level = str(profile.level or '').strip().upper()
    if existing_estimate not in VALID_STUDENT_LEVELS and existing_level in VALID_STUDENT_LEVELS:
        profile.estimated_level = existing_level
        update_fields.append('estimated_level')

    profile.level = normalized_level
    if confirm:
        profile.confirmed_level = normalized_level
        update_fields.append('confirmed_level')

    profile.save(update_fields=update_fields)
    return profile, previous_level


@transaction.atomic
def student_profile_update(*, user, validated_data):
    """Öğrencinin izin verilen profil alanlarını günceller; hesap onay/aktivasyon bayraklarına dokunmaz."""
    profile = StudentProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        raise AccountNotFoundError('Profil bulunamadı.')

    allowed_fields = (
        'father_name',
        'mother_name',
        'place_of_birth',
        'date_of_birth',
        'nationality',
        'phone',
        'phone_secondary',
        'email_address',
        'identity_type',
        'identity_document',
        'discount_document',
    )
    update_fields = []
    for field in allowed_fields:
        if field in validated_data:
            value = validated_data[field]
            if field in ('identity_document', 'discount_document') and value is None:
                continue
            setattr(profile, field, value)
            update_fields.append(field)

    try:
        if update_fields:
            profile.save(update_fields=update_fields)
    except IntegrityError as exc:
        raise AccountConflictError('Profil güncellenirken benzersizlik kuralı ihlal edildi.') from exc

    return profile
