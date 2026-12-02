import logging

from django.db import connection, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.language_utils import (
    filter_profiles_by_language,
    get_instructor_language,
    get_language_display,
)
from accounts.permissions import IsAdminRole, IsInstructorRole
from accounts.selectors import (
    admin_dashboard_stats_get,
    admin_student_detail_get,
    admin_student_list_queryset,
    resolve_student_approval_status,
)
from accounts.serializers import AdminStudentListSerializer, AdminStudentReviewSerializer
from accounts.services import AccountServiceError, student_application_review
from exams.level_rules import annotate_level_confirmation, get_student_level_status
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
    try:
        data = request.data
        files = request.FILES

        # Adım A: TC / Pasaport üzerinden Aday tablosunda get_or_create mantığı
        tc_pasaport_no = data.get('tc_pasaport_no', '')
        if not tc_pasaport_no:
            return Response({"error": "tc_pasaport_no zorunludur!"}, status=status.HTTP_400_BAD_REQUEST)

        def parse_date(date_str):
            if not date_str or date_str.lower() in ['undefined', 'null']:
                return None
            return date_str

        aday, created = Aday.objects.get_or_create(
            tc_pasaport_no=tc_pasaport_no,
            defaults={
                'kimlik_tipi': data.get('kimlik_tipi', ''),
                'ad': data.get('ad', ''),
                'soyad': data.get('soyad', ''),
                'telefon1': data.get('telefon1', ''),
                'telefon2': data.get('telefon2', ''),
                'eposta': data.get('eposta', ''),
                'baba_adi': data.get('baba_adi', ''),
                'anne_adi': data.get('anne_adi', ''),
                'dogum_yeri': data.get('dogum_yeri', ''),
                'dogum_tarihi': parse_date(data.get('dogum_tarihi')),
            },
        )

        if not created:
            aday.kimlik_tipi = data.get('kimlik_tipi', aday.kimlik_tipi)
            aday.ad = data.get('ad', aday.ad)
            aday.soyad = data.get('soyad', aday.soyad)
            aday.telefon1 = data.get('telefon1', aday.telefon1)
            aday.telefon2 = data.get('telefon2', aday.telefon2)
            aday.eposta = data.get('eposta', aday.eposta)
            aday.baba_adi = data.get('baba_adi', aday.baba_adi)
            aday.anne_adi = data.get('anne_adi', aday.anne_adi)
            aday.dogum_yeri = data.get('dogum_yeri', aday.dogum_yeri)

            dt = parse_date(data.get('dogum_tarihi'))
            if dt:
                aday.dogum_tarihi = dt
            aday.save()

        # Uyruk güncellemesi
        uyruk_id = data.get('uyruk')
        if uyruk_id and uyruk_id.isdigit():
            try:
                aday.uyruk = Uyruk.objects.get(id=int(uyruk_id))
                aday.save()
            except Uyruk.DoesNotExist:
                pass

        # Adım B: basvuru_tipi ve egitim_sekli ayrıştırma
        basvuru_tipi = data.get('basvuru_tipi', '')
        egitim_sekli = data.get('egitim_sekli', '')

        if not basvuru_tipi or not egitim_sekli:
            return Response(
                {"error": "basvuru_tipi ve egitim_sekli zorunludur!"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sube_id = data.get('sube')
        dil_id = data.get('dil')

        onay_bilgiler_dogru = str(data.get('onay_bilgiler_dogru', '')).lower() == 'true'
        onay_sorumluluk = str(data.get('onay_sorumluluk', '')).lower() == 'true'
        onay_fatura = str(data.get('onay_fatura', '')).lower() == 'true'
        onay_kursiyerlik = str(data.get('onay_kursiyerlik', '')).lower() == 'true'

        base_basvuru_data = {
            'aday': aday,
            'sube': Sube.objects.get(id=int(sube_id)) if sube_id and sube_id.isdigit() else None,
            'dil': Dil.objects.get(id=int(dil_id)) if dil_id and dil_id.isdigit() else None,
            'kimlik_dosyasi': files.get('kimlik_dosyasi'),
            'kayit_bilgi_notu': data.get('kayit_bilgi_notu', ''),
            'onay_bilgiler_dogru': onay_bilgiler_dogru,
            'onay_sorumluluk': onay_sorumluluk,
            'onay_fatura': onay_fatura,
            'onay_kursiyerlik': onay_kursiyerlik,
        }

        if basvuru_tipi == 'Kurs Ön Kayıt' and egitim_sekli == 'Yüz Yüze':
            seviye_id = data.get('seviye')
            indirim_id = data.get('indirim')
            basvuru = KursYuzYuze.objects.create(
                **base_basvuru_data,
                seviye=Seviye.objects.get(id=int(seviye_id)) if seviye_id and seviye_id.isdigit() else None,
                indirim=IndirimTuru.objects.get(id=int(indirim_id)) if indirim_id and indirim_id.isdigit() else None,
                indirim_kodu=data.get('indirim_kodu', ''),
                indirim_belgesi=files.get('indirim_belgesi'),
            )

        elif basvuru_tipi == 'Kurs Ön Kayıt' and egitim_sekli == 'Çevrim İçi':
            seviye_id = data.get('seviye')
            indirim_id = data.get('indirim')
            basvuru = KursCevrimIci.objects.create(
                **base_basvuru_data,
                seviye=Seviye.objects.get(id=int(seviye_id)) if seviye_id and seviye_id.isdigit() else None,
                indirim=IndirimTuru.objects.get(id=int(indirim_id)) if indirim_id and indirim_id.isdigit() else None,
                indirim_kodu=data.get('indirim_kodu', ''),
                indirim_belgesi=files.get('indirim_belgesi'),
                vize_turu=data.get('vize_turu', ''),
                kayit_turu=data.get('kayit_turu', ''),
                vize_baslangic=parse_date(data.get('vize_baslangic')),
                vize_bitis=parse_date(data.get('vize_bitis')),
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
                vize_baslangic=parse_date(data.get('vize_baslangic')),
                vize_bitis=parse_date(data.get('vize_bitis')),
                turkiye_adresi=data.get('turkiye_adresi', ''),
                ulke_adresi=data.get('ulke_adresi', ''),
                ulke_telefonu=data.get('ulke_telefonu', ''),
            )

        else:
            return Response(
                {"error": "Geçersiz başvuru tipi veya eğitim şekli."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Adım D: Eşzamanlı CustomUser oluşturma (accounts altyapısı için)
        try:
            from accounts.models import CustomUser
            if not CustomUser.objects.filter(username=tc_pasaport_no).exists():
                user = CustomUser(
                    username=tc_pasaport_no,
                    last_name=data.get('soyad', ''),
                    first_name=data.get('ad', ''),
                    user_type='STUDENT',
                    is_active=False,  # Süper admin onaylayana kadar pasif kalacak
                )
                user.set_password(data.get('password'))
                user.save()
        except Exception:
            logger.exception('Başvuru sırasında CustomUser oluşturulamadı.')

        return Response(
            {"message": "Başvuru başarıyla alındı", "basvuru_id": basvuru.id},
            status=status.HTTP_201_CREATED,
        )

    except Exception:
        logger.exception('Başvuru işlenirken beklenmeyen bir hata oluştu.')
        return Response(
            {"error": "Başvuru işlenirken bir hata oluştu."},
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

    def build_file_url(file_field):
        if file_field and hasattr(file_field, 'name') and file_field.name:
            return request.build_absolute_uri(file_field.url)
        return None

    basvurular = []
    if profile:
        status_code = resolve_student_approval_status(user, profile)
        basvurular.append({
            'basvuru_id': profile.id,
            'basvuru_turu': profile.get_application_type_display() if profile.application_type else 'Kurs / Sınav',
            'durum': status_code,
            'basvuru_tarihi': str(user.date_joined.date()) if user.date_joined else '-',
            'sube': profile.branch or '-',
            'dil': profile.language or '-',
            'seviye': profile.level or '-',
            'kimlik_dosyasi_url': build_file_url(profile.identity_document),
            'indirim_belgesi_url': build_file_url(profile.discount_document),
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
        profile = getattr(user, 'student_profile', None)
        return Response({
            "message": message,
            "durum": resolve_student_approval_status(user, profile),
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
        from accounts.models import StudentProfile
        instructor_lang = get_instructor_language(request.user)
        my_students_qs = filter_profiles_by_language(
            StudentProfile.objects.all(),
            instructor_lang,
        )

        active_students_count = my_students_qs.filter(user__is_active=True).count()

        from exams.models import StudentAnswer
        pending_assignments_count = StudentAnswer.objects.filter(
            student__student_profile__in=my_students_qs,
            score__isnull=True,
            text_answer__isnull=False,
        ).exclude(
            text_answer=''
        ).count()

        unread_messages_count = 0

        stats = {
            'active_students': active_students_count,
            'pending_assignments': pending_assignments_count,
            'unread_messages': unread_messages_count,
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
