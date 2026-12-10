from collections import defaultdict

from django.db.models import Count, Q
from django.urls import reverse

from exams.level_rules import get_student_level_status
from exams.selectors import exam_sessions_completed_today_count
from tomer_core.datetime_utils import format_tr_date, format_tr_datetime

from .language_utils import (
    canonicalize_language,
    get_language_catalog,
    get_language_display,
    language_query,
)
from .models import CustomUser, InstructorProfile, StudentProfile


APPROVAL_STATUS_LABELS = dict(StudentProfile.APPROVAL_STATUS_CHOICES)

STATUS_FILTER_MAP = {
    'bekleyen': 'BEKLIYOR',
    'bekliyor': 'BEKLIYOR',
    'pending': 'BEKLIYOR',
    'onayli': 'ONAYLANDI',
    'onaylandi': 'ONAYLANDI',
    'aktif': 'ONAYLANDI',
    'approved': 'ONAYLANDI',
    'reddedilen': 'REDDEDILDI',
    'reddedildi': 'REDDEDILDI',
    'rejected': 'REDDEDILDI',
}


def resolve_effective_user_role(user):
    """
    accounts.permissions._is_admin ile birebir uyumlu etkin rol çözümlemesi.
    Django createsuperuser hesaplarında user_type varsayılanı STUDENT kalsa bile
    is_superuser veya is_staff True ise etkin rol ADMIN olarak döndürülür.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return ''
    if user.is_superuser or user.is_staff or str(getattr(user, 'user_type', '')).strip().upper() == 'ADMIN':
        return 'ADMIN'
    return str(getattr(user, 'user_type', '') or '').strip().upper()


def authenticated_user_profile_data_get(*, user, request=None):
    """
    Tüm oturumlu roller (ADMIN, INSTRUCTOR, STUDENT, superuser/staff) için
    403/404 üretmeden kimlik, rol ve role özgü profil bilgisini döndürür.
    """
    user.refresh_from_db()
    effective_role = resolve_effective_user_role(user)

    user_data = {
        'id': user.id,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'ad': user.first_name,
        'soyad': user.last_name,
        'email': user.email or '',
        'user_type': effective_role,
        'is_active': bool(user.is_active),
        'is_first_login': bool(user.is_first_login),
        'must_change_password': bool(user.must_change_password),
        'is_superuser': bool(user.is_superuser),
        'is_staff': bool(user.is_staff),
    }

    data = {
        'id': user.id,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'user_type': effective_role,
        'is_active': bool(user.is_active),
        'is_first_login': bool(user.is_first_login),
        'must_change_password': bool(user.must_change_password),
        'is_superuser': bool(user.is_superuser),
        'is_staff': bool(user.is_staff),
        'user': user_data,
        'adSoyad': f'{user.first_name} {user.last_name}'.strip() or user.username,
        'tcNo': user.username,
        'email': user.email or '',
        'kayitTarihi': format_tr_date(user.date_joined),
        'basvuruTipi': 'Kurs / Sınav',
        'tahminiSeviye': 'A1',
        'father_name': '',
        'mother_name': '',
        'place_of_birth': '',
        'date_of_birth': '',
        'nationality': '',
        'phone': '',
        'identity_type': '',
        'identity_no': '',
        'identity_document_url': None,
        'discount_document_url': None,
        'identity_document_download_url': None,
        'discount_document_download_url': None,
        'is_profile_complete': False,
    }

    if effective_role == 'INSTRUCTOR':
        instructor_profile = InstructorProfile.objects.filter(user=user).first()
        if instructor_profile:
            department = instructor_profile.department or ''
            department_display = instructor_profile.get_department_display()
            data['department'] = department
            data['department_display'] = department_display
            user_data['department'] = department
            user_data['department_display'] = department_display

    elif effective_role == 'STUDENT':
        profile = StudentProfile.objects.filter(user=user).first()
        if profile:
            level_status = get_student_level_status(profile)
            data['language'] = get_language_display(profile.language) if profile.language else ''
            data['canonical_language'] = canonicalize_language(profile.language) if profile.language else ''
            data['tahminiSeviye'] = level_status['estimated_level'] or 'A1'
            data['kesinSeviye'] = level_status['confirmed_level']
            data['estimated_level'] = level_status['estimated_level']
            data['confirmed_level'] = level_status['confirmed_level']
            data['basvuruTipi'] = (
                profile.get_application_type_display() if profile.application_type else 'Kurs / Sınav'
            )
            data['father_name'] = profile.father_name or ''
            data['mother_name'] = profile.mother_name or ''
            data['place_of_birth'] = profile.place_of_birth or ''
            data['date_of_birth'] = str(profile.date_of_birth) if profile.date_of_birth else ''
            data['nationality'] = profile.nationality or ''
            data['phone'] = profile.phone or ''
            data['identity_type'] = profile.identity_type or ''
            data['identity_no'] = profile.identity_no or ''
            data['email'] = profile.email_address or user.email or ''
            if profile.identity_document and profile.identity_document.name:
                dl_url = reverse(
                    'student-document-download',
                    kwargs={'student_id': user.id, 'doc_type': 'identity'},
                )
                protected_url = request.build_absolute_uri(dl_url) if request is not None else dl_url
                data['identity_document_url'] = protected_url
                data['identity_document_download_url'] = protected_url
            if profile.discount_document and profile.discount_document.name:
                dl_url = reverse(
                    'student-document-download',
                    kwargs={'student_id': user.id, 'doc_type': 'discount'},
                )
                protected_url = request.build_absolute_uri(dl_url) if request is not None else dl_url
                data['discount_document_url'] = protected_url
                data['discount_document_download_url'] = protected_url
            required = [profile.father_name, profile.mother_name, profile.place_of_birth]
            data['is_profile_complete'] = all(f and f not in ['-', '', 'Belirtilmedi'] for f in required)

    return data


def _student_users_base_queryset():
    """Süper kullanıcı/staff ve profilsiz yetim hesapları hariç tutan temel öğrenci sorgusu."""
    return CustomUser.objects.filter(
        user_type='STUDENT',
        is_staff=False,
        is_superuser=False,
        student_profile__isnull=False,
    )


def resolve_student_approval_status(user, profile):
    """StudentProfile.approval_status alanını tek gerçeklik kaynağı olarak okur."""
    if profile is not None and profile.approval_status:
        return profile.approval_status
    if profile is not None and profile.is_approved:
        return 'ONAYLANDI'
    return 'ONAYLANDI' if user.is_active else 'BEKLIYOR'


def admin_dashboard_stats_get():
    """
    Admin paneli özet istatistiklerini eski KursYuzYuze/SinavYuzYuze tabloları yerine
    tek gerçeklik kaynağı olan CustomUser + StudentProfile üzerinden N+1 olmadan hesaplar.
    """
    student_counts = _student_users_base_queryset().aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(student_profile__approval_status='BEKLIYOR')),
        approved=Count('id', filter=Q(student_profile__approval_status='ONAYLANDI')),
        rejected=Count('id', filter=Q(student_profile__approval_status='REDDEDILDI')),
    )

    instructor_counts = CustomUser.objects.filter(
        user_type='INSTRUCTOR',
        instructor_profile__isnull=False,
    ).aggregate(
        total=Count('id'),
        active=Count('id', filter=Q(is_active=True)),
    )

    # Dil / branş dağılımı (tek sorgu + kanonik dil eşlemesi)
    lang_totals = defaultdict(int)
    raw_language_rows = (
        StudentProfile.objects.filter(
            user__user_type='STUDENT',
            user__is_staff=False,
            user__is_superuser=False,
        )
        .values('language')
        .annotate(count=Count('id'))
    )
    for row in raw_language_rows:
        canonical = canonicalize_language(row.get('language')) or 'diger'
        lang_totals[canonical] += row['count']

    language_distribution = []
    for item in get_language_catalog():
        key = item['key']
        language_distribution.append({
            'language': key,
            'label': item['short_display'] or item['display'],
            'count': lang_totals.get(key, 0),
        })

    recent_users = (
        _student_users_base_queryset()
        .select_related('student_profile')
        .order_by('-date_joined')[:5]
    )

    recent_applications = []
    for student in recent_users:
        profile = getattr(student, 'student_profile', None)
        status_code = resolve_student_approval_status(student, profile)
        full_name = f'{student.first_name} {student.last_name}'.strip() or student.username
        recent_applications.append({
            'id': f'STU-{student.id:03d}',
            'user_id': student.id,
            'tc': student.username,
            'ad_soyad': full_name,
            'basvuru_tarihi': format_tr_datetime(student.date_joined),
            'durum': APPROVAL_STATUS_LABELS.get(status_code, status_code),
            'durum_code': status_code,
            'dil': get_language_display(profile.language) if profile and profile.language else 'Belirtilmedi',
            'seviye': profile.level if profile and profile.level else '-',
            'basvuru_turu': (
                profile.get_application_type_display()
                if profile and profile.application_type
                else 'Genel Başvuru'
            ),
        })

    return {
        'total_students': student_counts['total'],
        'pending_approvals': student_counts['pending'],
        'approved_students': student_counts['approved'],
        'rejected_students': student_counts['rejected'],
        'active_instructors': instructor_counts['active'],
        'total_instructors': instructor_counts['total'],
        'exams_solved_today': exam_sessions_completed_today_count(),
        'language_distribution': language_distribution,
        'recent_applications': recent_applications,
    }


def admin_student_list_queryset(*, status_filter=None, search=None, language=None):
    """
    Admin öğrenci listesi sorgusu (select_related ile N+1 temizlenmiş).
    """
    queryset = (
        _student_users_base_queryset()
        .select_related('student_profile')
        .order_by('-date_joined')
    )

    if status_filter:
        normalized_status = str(status_filter).strip().lower()
        if normalized_status not in ('all', 'tumu', 'hepsi'):
            mapped_status = STATUS_FILTER_MAP.get(normalized_status)
            if mapped_status:
                queryset = queryset.filter(student_profile__approval_status=mapped_status)

    if search:
        term = str(search).strip()
        if term:
            queryset = queryset.filter(
                Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
                | Q(username__icontains=term)
                | Q(email__icontains=term)
                | Q(student_profile__identity_no__icontains=term)
            )

    if language:
        canonical = canonicalize_language(language)
        if canonical:
            queryset = queryset.filter(language_query('student_profile__language', canonical))

    return queryset


def admin_student_detail_get(*, identifier):
    """TC/username üzerinden öğrenci ve profilini tek sorguda döndürür."""
    return (
        _student_users_base_queryset()
        .filter(username=identifier)
        .select_related('student_profile')
        .first()
    )


def instructor_list_queryset(*, search=None, department=None, is_active=None):
    """Admin eğitmen listesi sorgusu (select_related ile N+1 temizlenmiş)."""
    queryset = (
        CustomUser.objects.filter(user_type='INSTRUCTOR', instructor_profile__isnull=False)
        .select_related('instructor_profile')
        .order_by('-date_joined')
    )

    if search:
        term = str(search).strip()
        if term:
            queryset = queryset.filter(
                Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
                | Q(email__icontains=term)
                | Q(username__icontains=term)
                | Q(instructor_profile__sicil_no__icontains=term)
            )

    if department:
        canonical = canonicalize_language(department)
        if canonical:
            queryset = queryset.filter(instructor_profile__department=canonical)

    if is_active is not None:
        normalized = str(is_active).strip().lower()
        if normalized in ('true', '1', 'yes'):
            queryset = queryset.filter(is_active=True)
        elif normalized in ('false', '0', 'no'):
            queryset = queryset.filter(is_active=False)

    return queryset


def instructor_get_by_id(*, instructor_id):
    return (
        CustomUser.objects.filter(user_type='INSTRUCTOR', id=instructor_id)
        .select_related('instructor_profile')
        .first()
    )


def instructor_ids_for_language(*, canonical_language):
    """
    Verilen kanonik dil branşına ait eğitmenlerin kullanıcı ID'lerini döndürür.
    Diğer modüller (ör. communications, education) için açık salt-okunur selector.
    """
    if not canonical_language:
        return InstructorProfile.objects.none().values_list('user_id', flat=True)
    return InstructorProfile.objects.filter(
        language_query('department', canonical_language)
    ).values_list('user_id', flat=True)


def student_profile_get(*, user, lock_row=False):
    """Öğrencinin StudentProfile kaydını salt-okunur (veya atomik kilitli) olarak döndürür."""
    queryset = StudentProfile.objects.filter(user=user)
    if lock_row:
        queryset = queryset.select_for_update()
    return queryset.first()


def student_profile_queryset_for_user(*, user):
    """Öğrenci profili sorgusunu diğer modüllerin annotate edebilmesi için salt-okunur döndürür."""
    return StudentProfile.objects.filter(user=user)


def username_exists(*, username):
    """Verilen kullanıcı adının (TC/pasaport no) sistemde kayıtlı olup olmadığını kontrol eder."""
    cleaned = str(username or '').strip()
    if not cleaned:
        return False
    return CustomUser.objects.filter(username=cleaned).exists()


def student_profile_by_identity_no(*, identity_no):
    """Kimlik/pasaport numarasıyla öğrenci profilini ve kullanıcısını tek sorguda döndürür."""
    return (
        StudentProfile.objects.select_related('user')
        .filter(identity_no=identity_no)
        .first()
    )


def student_profiles_for_language(*, canonical_language):
    """Verilen kanonik dil branşına ait öğrenci profillerini select_related('user') ile döndürür."""
    if not canonical_language:
        return StudentProfile.objects.none()
    return (
        StudentProfile.objects.select_related('user')
        .filter(language_query('language', canonical_language))
    )


def student_user_with_profile_get(*, student_id):
    """ID üzerinden STUDENT rolündeki kullanıcıyı profiliyle birlikte tek sorguda döndürür."""
    return (
        CustomUser.objects.filter(id=student_id, user_type__iexact='STUDENT')
        .select_related('student_profile')
        .first()
    )


def instructor_has_related_records(*, instructor_user):
    """
    Eğitmen kullanıcısının profil/token/log dışındaki ilişkili akademik kayıtlarını
    (duyuru, materyal, sınav vb.) modüller arası doğrudan model importu yapmadan denetler.
    """
    ignored_models = {
        'instructorprofile',
        'studentprofile',
        'experimenteventlog',
        'outstandingtoken',
        'logentry',
    }
    for relation in CustomUser._meta.related_objects:
        related_model_name = relation.related_model._meta.model_name
        if related_model_name in ignored_models:
            continue
        accessor = relation.get_accessor_name()
        if not accessor or not hasattr(instructor_user, accessor):
            continue
        try:
            manager = getattr(instructor_user, accessor)
            if hasattr(manager, 'exists') and manager.exists():
                return True
        except Exception:
            continue
    return False
