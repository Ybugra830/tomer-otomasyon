import re

IDENTITY_NO_REGEX = re.compile(r'^[A-Za-z0-9]{6,20}$', re.ASCII)
TC_IDENTITY_REGEX = IDENTITY_NO_REGEX
PHONE_ALLOWED_CHARS_REGEX = re.compile(r'^\+?[\d\s\-()]+$')
PASSWORD_SPECIAL_CHAR_REGEX = re.compile(r'[^A-Za-z0-9\s]')

IDENTITY_MIN_LENGTH = 6
IDENTITY_MAX_LENGTH = 20
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 64
PHONE_MIN_DIGITS = 10
PHONE_MAX_DIGITS = 15


def validate_tc_identity_no(value):
    """T.C. Kimlik No (11 rakam) veya Pasaport No (6-20 harf/rakam) kuralını doğrular."""
    cleaned = str(value or '').strip()
    if not cleaned:
        raise ValueError('T.C. Kimlik / Pasaport No alanı zorunludur.')
    if not IDENTITY_NO_REGEX.fullmatch(cleaned):
        raise ValueError(
            'T.C. Kimlik / Pasaport No 6 ile 20 karakter arasında yalnızca harf ve rakamdan oluşmalıdır.'
        )
    return cleaned.upper()


def validate_phone_number(value, *, required=False):
    """Telefon numarasında harf/geçersiz sembolü reddeder ve 10-15 rakam kuralını uygular."""
    cleaned = str(value or '').strip()
    if not cleaned:
        if required:
            raise ValueError('Telefon numarası zorunludur.')
        return ''
    if any(ch.isalpha() for ch in cleaned):
        raise ValueError('Telefon numarası harf içeremez.')
    if not PHONE_ALLOWED_CHARS_REGEX.fullmatch(cleaned):
        raise ValueError('Telefon numarası yalnızca rakam ve başta opsiyonel + işareti içerebilir.')
    digits = re.sub(r'\D', '', cleaned)
    if not (PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS):
        raise ValueError(
            f'Telefon numarası {PHONE_MIN_DIGITS} ile {PHONE_MAX_DIGITS} rakam arasında olmalıdır.'
        )
    return cleaned


def validate_password_policy(value):
    """Standart şifre politikasını (8-64 karakter, büyük/küçük harf, rakam, özel karakter) uygular."""
    password = str(value or '')
    if not password or not password.strip():
        raise ValueError('Şifre alanı boş bırakılamaz.')
    if len(password) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(
            f'Şifre en az {PASSWORD_MIN_LENGTH}, en fazla {PASSWORD_MAX_LENGTH} karakter olmalıdır.'
        )
    if not any(ch.isupper() for ch in password):
        raise ValueError('Şifre en az 1 büyük harf içermelidir.')
    if not any(ch.islower() for ch in password):
        raise ValueError('Şifre en az 1 küçük harf içermelidir.')
    if not any(ch.isdigit() for ch in password):
        raise ValueError('Şifre en az 1 rakam içermelidir.')
    if not PASSWORD_SPECIAL_CHAR_REGEX.search(password):
        raise ValueError('Şifre en az 1 özel karakter (!@#$%^&*._- vb.) içermelidir.')
    return password
