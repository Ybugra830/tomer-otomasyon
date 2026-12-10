import logging
import os

from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.language_utils import (
    get_instructor_language,
    get_language_display,
)
from accounts.permissions import IsAdminRole, IsInstructorRole
from accounts.selectors import (
    admin_dashboard_stats_get,
    admin_student_detail_get,
    admin_student_list_queryset,
    resolve_student_approval_status,
    student_profiles_for_language,
    username_exists,
)
from accounts.serializers import (
    ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS,
    MAX_IDENTITY_DOCUMENT_SIZE,
    AdminStudentListSerializer,
    AdminStudentReviewSerializer,
)
from accounts.services import AccountServiceError, student_application_review, student_register
from accounts.validators import (
    validate_password_policy,
    validate_phone_number,
    validate_tc_identity_no,
)
from exams.level_rules import annotate_level_confirmation, get_student_level_status
from exams.selectors import pending_text_answers_count_for_profiles
from tomer_core.pagination import AdminStandardPagination
from .models import (
    Aday,
    Dil,
    IndirimTuru,
    KursCevrimIci,
    KursYuzYuze,
    Seviye,
    SinavCevrimIci,
    SinavTuru,
    SinavYuzYuze,
    Sube,
    Uyruk,
)


logger = logging.getLogger(__name__)


class ApplicationRateThrottle(UserRateThrottle):
    scope = 'auth'


# 0. SAĞLIK KONTROLÜ (HEALTH CHECK)

@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([])
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        logger.exception('Health check veritabanı bağlantı hatası.')
        response = Response(
            {'status': 'error', 'database': 'error'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        response['Cache-Control'] = 'no-store'
        return response

    response = Response(
        {'status': 'ok', 'database': 'ok'},
        status=status.HTTP_200_OK,
    )
    response['Cache-Control'] = 'no-store'
    return response


# 1. REFERANS VERİLERİ (SADECE OKUMA - GET)

@api_view(['GET'])
@permission_classes([AllowAny])
def getUyruklar(request):
    return Response(list(Uyruk.objects.values('id', 'ad')))


@api_view(['GET'])
@permission_classes([AllowAny])
def getDiller(request):
    return Response(list(Dil.objects.values('id', 'ad')))


@api_view(['GET'])
@permission_classes([AllowAny])
def getSeviyeler(request):
    return Response(list(Seviye.objects.values('id', 'ad')))


@api_view(['GET'])
@permission_classes([AllowAny])
def getSubeler(request):
    return Response(list(Sube.objects.values('id', 'ad', 'egitim_sekli')))


@api_view(['GET'])
@permission_classes([AllowAny])
def getIndirimler(request):
    return Response(list(IndirimTuru.objects.values('id', 'ad')))


@api_view(['GET'])
@permission_classes([AllowAny])
def getSinavTurleri(request):
    return Response(list(SinavTuru.objects.values('id', 'ad')))


# 2. KAYIT İŞLEMLERİ (YAZMA - POST)

@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ApplicationRateThrottle])
@transaction.atomic
def process_application(request):
    def _validate_doc(file_obj, label):
        if file_obj is None:
            return None
        ext = os.path.splitext(getattr(file_obj, 'name', '') or '')[1].lower()
        if ext not in ALLOWED_IDENTITY_DOCUMENT_EXTENSIONS:
            return f'Yalnızca PDF, JPG, JPEG ve PNG uzantılı {label} yüklenebilir.'
        if getattr(file_obj, 'size', 0) > MAX_IDENTITY_DOCUMENT_SIZE:
            return f'{label} boyutu en fazla 5 MB olabilir.'
        return None

    def _parse_date(date_str):
        if not date_str or str(date_str).lower() in ['undefined', 'null']:
            return None
        return date_str

    def _resolve_fk(model_cls, raw_id, field_label):
        if raw_id in (None, '', 'null', 'undefined'):
            return None
        raw_str = str(raw_id).strip()
        if not raw_str.isdigit():
            raise ValueError(f'Geçersiz {field_label} seçimi.')
        obj = model_cls.objects.filter(id=int(raw_str)).first()
        if obj is None:
            raise ValueError(f'Belirtilen {field_label} bulunamadı.')
        return obj

    try:
        data = request.data
        files = request.FILES

        tc_pasaport_no = str(data.get('tc_pasaport_no') or '').strip()
        first_name = str(data.get('ad') or '').strip()
        last_name = str(data.get('soyad') or '').strip()
        password = str(data.get('password') or '').strip()
        basvuru_tipi = str(data.get('basvuru_tipi') or '').strip()
        egitim_sekli = str(data.get('egitim_sekli') or '').strip()

        if not tc_pasaport_no or not first_name or not last_name:
            return Response(
                {'error': 'tc_pasaport_no, ad ve soyad alanları zorunludur.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            tc_pasaport_no = validate_tc_identity_no(tc_pasaport_no)
            validate_password_policy(password)
            validate_phone_number(data.get('telefon1', ''), required=False)
            validate_phone_number(data.get('telefon2', ''), required=False)
        except ValueError as exc:
            return Response(
                {'error': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not basvuru_tipi or not egitim_sekli:
            return Response(
                {'error': 'basvuru_tipi ve egitim_sekli zorunludur!'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if (
            Aday.objects.filter(tc_pasaport_no=tc_pasaport_no).exists()
            or username_exists(username=tc_pasaport_no)
        ):
            return Response(
                {'error': 'Bu kimlik numarası ile daha önce başvuru oluşturulmuş.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        kimlik_file = files.get('kimlik_dosyasi')
        indirim_file = files.get('indirim_belgesi')
        for file_obj, label in ((kimlik_file, 'kimlik belgesi'), (indirim_file, 'indirim belgesi')):
            err_msg = _validate_doc(file_obj, label)
            if err_msg:
                return Response({'error': err_msg}, status=status.HTTP_400_BAD_REQUEST)

        try:
            uyruk_obj = _resolve_fk(Uyruk, data.get('uyruk'), 'uyruk')
            sube_obj = _resolve_fk(Sube, data.get('sube'), 'şube')
            dil_obj = _resolve_fk(Dil, data.get('dil'), 'dil')
            seviye_obj = _resolve_fk(Seviye, data.get('seviye'), 'seviye')
            indirim_obj = _resolve_fk(IndirimTuru, data.get('indirim'), 'indirim türü')
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        aday = Aday.objects.create(
            tc_pasaport_no=tc_pasaport_no,
            kimlik_tipi=data.get('kimlik_tipi', ''),
            ad=first_name,
            soyad=last_name,
            telefon1=data.get('telefon1', ''),
            telefon2=data.get('telefon2', ''),
            eposta=data.get('eposta', ''),
            baba_adi=data.get('baba_adi', ''),
            anne_adi=data.get('anne_adi', ''),
            dogum_yeri=data.get('dogum_yeri', ''),
            dogum_tarihi=_parse_date(data.get('dogum_tarihi')),
            uyruk=uyruk_obj,
        )

        onay_bilgiler_dogru = str(data.get('onay_bilgiler_dogru', '')).lower() == 'true'
        onay_sorumluluk = str(data.get('onay_sorumluluk', '')).lower() == 'true'
        onay_fatura = str(data.get('onay_fatura', '')).lower() == 'true'
        onay_kursiyerlik = str(data.get('onay_kursiyerlik', '')).lower() == 'true'

        base_basvuru_data = {
            'aday': aday,
            'sube': sube_obj,
            'dil': dil_obj,
            'kimlik_dosyasi': kimlik_file,
            'kayit_bilgi_notu': data.get('kayit_bilgi_notu', ''),
            'onay_bilgiler_dogru': onay_bilgiler_dogru,
            'onay_sorumluluk': onay_sorumluluk,
            'onay_fatura': onay_fatura,
            'onay_kursiyerlik': onay_kursiyerlik,
        }

        if basvuru_tipi == 'Kurs Ön Kayıt' and egitim_sekli == 'Yüz Yüze':
            basvuru = KursYuzYuze.objects.create(
                **base_basvuru_data,
                seviye=seviye_obj,
                indirim=indirim_obj,
                indirim_kodu=data.get('indirim_kodu', ''),
                indirim_belgesi=indirim_file,
            )
        elif basvuru_tipi == 'Kurs Ön Kayıt' and egitim_sekli == 'Çevrim İçi':
            basvuru = KursCevrimIci.objects.create(
                **base_basvuru_data,
                seviye=seviye_obj,
                indirim=indirim_obj,
                indirim_kodu=data.get('indirim_kodu', ''),
                indirim_belgesi=indirim_file,
                vize_turu=data.get('vize_turu', ''),
                kayit_turu=data.get('kayit_turu', ''),
                vize_baslangic=_parse_date(data.get('vize_baslangic')),
                vize_bitis=_parse_date(data.get('vize_bitis')),
                turkiye_adresi=data.get('turkiye_adresi', ''),
                ulke_adresi=data.get('ulke_adresi', ''),
                ulke_telefonu=data.get('ulke_telefonu', ''),
            )
        elif basvuru_tipi == 'Sınav Ön Kayıt' and egitim_sekli == 'Yüz Yüze':
            basvuru = SinavYuzYuze.objects.create(
                **base_basvuru_data,
                sinav_turu=data.get('sinav_turu', ''),
            )
        elif basvuru_tipi == 'Sınav Ön Kayıt' and egitim_sekli == 'Çevrim İçi':
            basvuru = SinavCevrimIci.objects.create(
                **base_basvuru_data,
                sinav_turu=data.get('sinav_turu', ''),
                vize_turu=data.get('vize_turu', ''),
                vize_baslangic=_parse_date(data.get('vize_baslangic')),
                vize_bitis=_parse_date(data.get('vize_bitis')),
                turkiye_adresi=data.get('turkiye_adresi', ''),
                ulke_adresi=data.get('ulke_adresi', ''),
                ulke_telefonu=data.get('ulke_telefonu', ''),
            )
        else:
            return Response(
                {'error': 'Geçersiz başvuru tipi veya eğitim şekli.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if kimlik_file is not None and hasattr(kimlik_file, 'seek'):
            kimlik_file.seek(0)

        _user, _profile = student_register(
            identity_no=tc_pasaport_no,
            first_name=first_name,
            last_name=last_name,
            password=password,
            email=data.get('eposta', ''),
            phone=data.get('telefon1', ''),
            language=dil_obj.ad if dil_obj else 'Türkçe',
            level=seviye_obj.ad if seviye_obj else 'A1',
            identity_document=kimlik_file,
        )

        return Response(
            {'message': 'Başvuru başarıyla alındı', 'basvuru_id': basvuru.id},
            status=status.HTTP_201_CREATED,
        )

    except AccountServiceError as exc:
        return Response({'error': str(exc)}, status=exc.status_code)
    except Exception:
        logger.exception('Başvuru işlenirken beklenmeyen bir hata oluştu.')
        return Response(
            {'error': 'Başvuru işlenirken bir hata oluştu.'},
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(['GET'])
@permission_classes([IsAdminRole])
def get_dashboard_stats(request):
    try:
        stats = admin_dashboard_stats_get()
        return Response(stats, status=status.HTTP_200_OK)
    except Exception:
        logger.exception('Admin dashboard istatistikleri yüklenirken hata oluştu.')
        return Response(
            {"error": "Sunucu tarafında beklenmeyen bir hata oluştu."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['GET'])
@permission_classes([IsAdminRole])
def get_admin_dashboard_data(request):
    try:
        queryset = admin_student_list_queryset(
            status_filter=request.query_params.get('status'),
            search=request.query_params.get('search'),
            language=request.query_params.get('language'),
        )
        paginator = AdminStandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = AdminStudentListSerializer(page, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)
    except Exception:
        logger.exception('Admin öğrenci listesi yüklenirken hata oluştu.')
        return Response(
            {"error": "Sunucu tarafında beklenmeyen bir hata oluştu."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['GET'])
@permission_classes([IsAdminRole])
def get_application_detail(request, tc_no):
    """Süper Admin: Bir adayın tüm detay bilgilerini tek sorguda getirir (StudentProfile)."""
    user = admin_student_detail_get(identifier=tc_no)
    if user is None:
        return Response({"error": "Aday bulunamadı."}, status=status.HTTP_404_NOT_FOUND)

    profile = getattr(user, 'student_profile', None)
    aday_data = {
        'id': user.id,
        'tc_pasaport_no': user.username,
        'kimlik_tipi': profile.get_identity_type_display() if profile and profile.identity_type else '-',
        'ad': user.first_name,
        'soyad': user.last_name,
        'telefon1': profile.phone if profile and profile.phone else '-',
        'telefon2': profile.phone_secondary if profile and profile.phone_secondary else '-',
        'eposta': (profile.email_address if profile and profile.email_address else user.email) or '-',
        'baba_adi': profile.father_name if profile and profile.father_name else '-',
        'anne_adi': profile.mother_name if profile and profile.mother_name else '-',
        'dogum_yeri': profile.place_of_birth if profile and profile.place_of_birth else '-',
        'dogum_tarihi': str(profile.date_of_birth) if profile and profile.date_of_birth else '-',
        'uyruk': profile.nationality if profile and profile.nationality else '-',
    }

    basvurular = []
    if profile:
        status_code = resolve_student_approval_status(user, profile)
        identity_dl_url = (
            request.build_absolute_uri(
                reverse('student-document-download', kwargs={'student_id': user.id, 'doc_type': 'identity'})
            )
            if profile.identity_document and profile.identity_document.name
            else None
        )
        discount_dl_url = (
            request.build_absolute_uri(
                reverse('student-document-download', kwargs={'student_id': user.id, 'doc_type': 'discount'})
            )
            if profile.discount_document and profile.discount_document.name
            else None
        )
        basvurular.append({
            'basvuru_id': profile.id,
            'basvuru_turu': profile.get_application_type_display() if profile.application_type else 'Kurs / Sınav',
            'durum': status_code,
            'basvuru_tarihi': str(user.date_joined.date()) if user.date_joined else '-',
            'sube': profile.branch or '-',
            'dil': profile.language or '-',
            'seviye': profile.level or '-',
            'kimlik_dosyasi_url': identity_dl_url,
            'indirim_belgesi_url': discount_dl_url,
            'kimlik_dosyasi_download_url': identity_dl_url,
            'indirim_belgesi_download_url': discount_dl_url,
            'kayit_bilgi_notu': profile.additional_notes or '',
        })

    return Response({'aday': aday_data, 'basvurular': basvurular}, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAdminRole])
def review_student_application(request, user_id):
    """Süper Admin: Başvuruyu accounts.services üzerinden onaylar veya reddeder."""
    serializer = AdminStudentReviewSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"error": "Geçersiz işlem."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        user, message = student_application_review(
            admin_user=request.user,
            identifier=user_id,
            action=serializer.validated_data['action'],
        )
        if user is None:
            return Response({
                "message": message,
                "durum": "SILINDI",
                "deleted": True,
                "is_active": False,
            }, status=status.HTTP_200_OK)

        profile = getattr(user, 'student_profile', None)
        return Response({
            "message": message,
            "durum": resolve_student_approval_status(user, profile),
            "deleted": False,
            "is_active": user.is_active,
        }, status=status.HTTP_200_OK)
    except AccountServiceError as exc:
        return Response({"error": str(exc)}, status=exc.status_code)
    except Exception:
        logger.exception('Başvuru inceleme işlemi sırasında hata oluştu.')
        return Response(
            {"error": "İşlem sırasında beklenmeyen bir hata oluştu."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class InstructorDashboardSummaryView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request, *args, **kwargs):
        instructor_lang = get_instructor_language(request.user)
        my_students_qs = student_profiles_for_language(
            canonical_language=instructor_lang,
        )

        active_students_count = my_students_qs.filter(user__is_active=True).count()
        pending_assignments_count = pending_text_answers_count_for_profiles(
            student_profiles=my_students_qs,
        )

        stats = {
            'active_students': active_students_count,
            'pending_assignments': pending_assignments_count,
        }

        student_list = []
        confirmed_students_qs = annotate_level_confirmation(my_students_qs)
        for st_profile in confirmed_students_qs.select_related('user'):
            u = st_profile.user
            level_status = get_student_level_status(st_profile)
            student_list.append({
                'id': u.id,
                'ad': u.first_name,
                'soyad': u.last_name,
                'language': st_profile.language,
                'level': st_profile.level,
                'tahmini_seviye': level_status['estimated_level'],
                'estimated_level': level_status['estimated_level'],
                'kesinlesmis_seviye': level_status['confirmed_level'],
                'is_active': u.is_active,
                'durum': 'Aktif' if u.is_active else 'Beklemede',
            })

        instructor_branch = get_language_display(instructor_lang)

        response = Response({
            'stats': stats,
            'student_list': student_list,
            'instructor_branch': instructor_branch,
        }, status=status.HTTP_200_OK)
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        return response
