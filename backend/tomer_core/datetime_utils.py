from django.utils import timezone

TURKISH_MONTHS = (
    '',
    'Ocak',
    'Şubat',
    'Mart',
    'Nisan',
    'Mayıs',
    'Haziran',
    'Temmuz',
    'Ağustos',
    'Eylül',
    'Ekim',
    'Kasım',
    'Aralık',
)


def to_local_datetime(dt):
    """Bilinçli (aware) datetime değerlerini aktif saat dilimine (Europe/Istanbul) çevirir."""
    if dt is None:
        return None
    if timezone.is_aware(dt):
        return timezone.localtime(dt)
    return dt


def format_tr_date(dt, default='-'):
    local_dt = to_local_datetime(dt)
    if local_dt is None:
        return default
    return local_dt.strftime('%d.%m.%Y')


def format_tr_datetime(dt, default='-'):
    local_dt = to_local_datetime(dt)
    if local_dt is None:
        return default
    return local_dt.strftime('%d.%m.%Y %H:%M')


def format_tr_date_verbose(dt, default='-'):
    local_dt = to_local_datetime(dt)
    if local_dt is None:
        return default
    month_name = TURKISH_MONTHS[local_dt.month]
    return f'{local_dt.day:02d} {month_name} {local_dt.year}'


def format_tr_datetime_verbose(dt, default='-'):
    local_dt = to_local_datetime(dt)
    if local_dt is None:
        return default
    month_name = TURKISH_MONTHS[local_dt.month]
    return f'{local_dt.day:02d} {month_name} {local_dt.year} - {local_dt:%H:%M}'
