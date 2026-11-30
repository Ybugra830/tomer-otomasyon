import logging

from django.db import IntegrityError
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import CustomUser, InstructorProfile, StudentProfile
from accounts.permissions import IsAdminRole, IsStudentRole
from accounts.selectors import (
    authenticated_user_profile_data_get,
    instructor_get_by_id,
    instructor_list_queryset,
    resolve_student_approval_status,
)
from accounts.serializers import (
    InstructorCreateSerializer,
    InstructorListSerializer,
    InstructorUpdateSerializer,
    StudentRegisterSerializer,
)
from accounts.services import (
    AccountServiceError,
    instructor_create,
    instructor_delete,
    instructor_update,
    student_register,
    user_force_password_change,
)
from tomer_core.pagination import AdminStandardPagination


logger = logging.getLogger(__name__)


class StudentProfileDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            data = authenticated_user_profile_data_get(user=request.user, request=request)
            response = Response(data, status=status.HTTP_200_OK)
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            return response
        except Exception:
            logger.exception('Profil bilgisi getirilirken beklenmeyen hata oluştu.')
            return Response(
                {'error': 'Profil bilgisi yüklenirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class CurrentUserMeView(StudentProfileDetailView):
    """Tüm oturumlu roller (ADMIN/INSTRUCTOR/STUDENT) için kimlik ve rol bilgisi ucu."""


class StudentLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'auth'

    def post(self, request):
        tc_pasaport_no = (request.data.get('tc_pasaport_no') or '').strip()
        password = request.data.get('password') or ''

        user = (
            CustomUser.objects.select_related('student_profile')
            .filter(username=tc_pasaport_no)
            .first()
        )

        if user and user.check_password(password) and user.user_type == 'STUDENT':
            profile = getattr(user, 'student_profile', None)
            approval_status = resolve_student_approval_status(user, profile)

            if approval_status == 'REDDEDILDI':
                return Response({
                    'detail': 'Başvurunuz reddedildiği için sisteme giriş yapamazsınız.',
                    'error': 'Başvurunuz reddedildiği için sisteme giriş yapamazsınız.',
                }, status=status.HTTP_403_FORBIDDEN)

            if not user.is_active:
                return Response({
                    'detail': 'Hesabınız henüz aktif değildir. Yönetici onayını bekleyiniz.',
                    'error': 'Hesabınız henüz aktif değildir. Yönetici onayını bekleyiniz.',
                }, status=status.HTTP_403_FORBIDDEN)

            # Şimdilik eski kullanıcıları etkilememesi için sabit False dönüyoruz
            is_profile_complete = False

            refresh = RefreshToken.for_user(user)
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'is_profile_complete': is_profile_complete,
                'is_active': user.is_active,
                'user': {
                    'ad': user.first_name,
                    'soyad': user.last_name,
                    'user_type': user.user_type,
                },
            }, status=status.HTTP_200_OK)

        return Response({
            'detail': 'Kimlik numarası veya şifre hatalı.',
            'error': 'Kimlik numarası veya şifre hatalı.',
        }, status=status.HTTP_401_UNAUTHORIZED)


class StudentRegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'auth'
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request):
        serializer = StudentRegisterSerializer(data=request.data)
        if not serializer.is_valid():
            first_error = 'Kayıt bilgilerinizi kontrol ediniz.'
            for field_errors in serializer.errors.values():
                if isinstance(field_errors, list) and field_errors:
                    first_error = str(field_errors[0])
                    break
            return Response(
                {
                    'detail': first_error,
                    'error': first_error,
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        validated = serializer.validated_data
        try:
            _user, profile = student_register(
                identity_no=validated['identityNo'],
                first_name=validated['firstName'],
                last_name=validated['lastName'],
                password=validated['password'],
                email=validated.get('email', ''),
                phone=validated.get('phone', ''),
                language=validated.get('language', 'Türkçe'),
                level=validated.get('level', 'A1'),
                identity_document=validated.get('identify_document'),
            )
        except AccountServiceError as exc:
            return Response(
                {'detail': str(exc), 'error': str(exc)},
                status=exc.status_code,
            )
        except Exception:
            logger.exception('Öğrenci kaydı oluşturulurken beklenmeyen hata oluştu.')
            return Response(
                {
                    'detail': 'Profil oluşturulurken bir hata oluştu.',
                    'error': 'Profil oluşturulurken bir hata oluştu.',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'detail': 'Kaydınız başarıyla alındı. Yönetici onayından sonra sisteme giriş yapabilirsiniz.',
                'message': 'Kaydınız başarıyla alındı. Yönetici onayından sonra sisteme giriş yapabilirsiniz.',
                'approval_status': profile.approval_status,
            },
            status=status.HTTP_201_CREATED,
        )


class StudentProfileUpdateView(APIView):
    """Öğrenci, eksik profil bilgilerini tamamlamak için bu endpoint'i kullanır."""
    permission_classes = [IsStudentRole]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request):
        user = request.user
        data = request.data

        try:
            profile = StudentProfile.objects.get(user=user)
        except StudentProfile.DoesNotExist:
            return Response({'error': 'Profil bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        # Metin alanlarını güncelle
        text_fields = [
            'father_name', 'mother_name', 'place_of_birth',
            'nationality', 'phone', 'phone_secondary',
            'email_address', 'identity_type', 'identity_no',
        ]
        for field in text_fields:
            val = data.get(field)
            if val is not None:
                setattr(profile, field, val)

        # Tarih alanı
        dob = data.get('date_of_birth')
        if dob and dob not in ['', 'null', 'undefined']:
            profile.date_of_birth = dob

        # Dosya alanları
        if request.FILES.get('identity_document'):
            profile.identity_document = request.FILES['identity_document']
        if request.FILES.get('discount_document'):
            profile.discount_document = request.FILES['discount_document']

        profile.save()

        # Kayıt başarıyla tamamlandıktan sonra kullanıcıyı anında aktif et!
        user.is_active = True
        user.save()

        return Response({
            'message': 'Profiliniz başarıyla güncellendi.',
            'detail': 'Profiliniz başarıyla güncellendi.',
        }, status=status.HTTP_200_OK)


class InstructorLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'auth'

    def post(self, request):
        username_input = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''

        user = None
        if username_input:
            if '@' in username_input:
                user = (
                    CustomUser.objects.filter(email__iexact=username_input, user_type='INSTRUCTOR')
                    .select_related('instructor_profile')
                    .first()
                )
            else:
                profile = (
                    InstructorProfile.objects.filter(sicil_no=username_input)
                    .select_related('user')
                    .first()
                )
                if profile is not None:
                    user = profile.user
                else:
                    user = (
                        CustomUser.objects.filter(username=username_input, user_type='INSTRUCTOR')
                        .select_related('instructor_profile')
                        .first()
                    )

        if user and user.user_type == 'INSTRUCTOR':
            if not user.is_active:
                return Response({
                    'detail': 'Hesabınız pasife alınmıştır. Lütfen yönetici ile iletişime geçiniz.',
                    'error': 'Hesabınız pasife alınmıştır. Lütfen yönetici ile iletişime geçiniz.',
                }, status=status.HTTP_401_UNAUTHORIZED)

            if user.check_password(password):
                refresh = RefreshToken.for_user(user)
                requires_password_change = bool(user.must_change_password or user.is_first_login)
                instructor_profile = getattr(user, 'instructor_profile', None)
                return Response({
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'is_first_login': requires_password_change,
                    'must_change_password': requires_password_change,
                    'user': {
                        'ad': user.first_name,
                        'soyad': user.last_name,
                        'user_type': user.user_type,
                        'department': instructor_profile.department if instructor_profile else '',
                    },
                }, status=status.HTTP_200_OK)

            return Response({
                'detail': 'Kimlik bilgileri veya şifre hatalı.',
                'error': 'Kimlik bilgileri veya şifre hatalı.',
            }, status=status.HTTP_401_UNAUTHORIZED)

        return Response({
            'detail': 'Eğitmen bulunamadı veya kimlik bilgileri hatalı.',
            'error': 'Eğitmen bulunamadı veya kimlik bilgileri hatalı.',
        }, status=status.HTTP_401_UNAUTHORIZED)


class InstructorCreateView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = InstructorCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            instructor, temporary_password = instructor_create(
                admin_user=request.user,
                **serializer.validated_data,
            )
        except AccountServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Eğitmen başarıyla eklendi. Geçici şifre yalnızca bu yanıtta tek seferlik gösterilir.',
            'instructor': InstructorListSerializer(instructor).data,
            'temporary_password': temporary_password,
            'must_change_password': instructor.must_change_password,
        }, status=status.HTTP_201_CREATED)


class InstructorListView(APIView):
    permission_classes = [IsAdminRole]
    pagination_class = AdminStandardPagination

    def get(self, request):
        """Sistemdeki tüm eğitmenleri sayfalı olarak listeler."""
        queryset = instructor_list_queryset(
            search=request.query_params.get('search'),
            department=request.query_params.get('department'),
            is_active=request.query_params.get('is_active'),
        )
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = InstructorListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class InstructorDetailUpdateDeleteView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [JSONParser]

    def get(self, request, instructor_id):
        instructor = instructor_get_by_id(instructor_id=instructor_id)
        if instructor is None:
            return Response({'error': 'Eğitmen bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(InstructorListSerializer(instructor).data, status=status.HTTP_200_OK)

    def patch(self, request, instructor_id):
        serializer = InstructorUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            instructor = instructor_update(
                admin_user=request.user,
                instructor_id=instructor_id,
                **serializer.validated_data,
            )
        except AccountServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Eğitmen bilgileri güncellendi.',
            'instructor': InstructorListSerializer(instructor).data,
        }, status=status.HTTP_200_OK)

    def delete(self, request, instructor_id):
        hard_delete = str(request.query_params.get('hard', '')).strip().lower() in ('1', 'true', 'yes')
        try:
            result = instructor_delete(
                admin_user=request.user,
                instructor_id=instructor_id,
                hard_delete=hard_delete,
            )
        except AccountServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        if result['deleted']:
            return Response(status=status.HTTP_204_NO_CONTENT)

        message = (
            'Eğitmenin ilişkili akademik kayıtları bulunduğundan silinmek yerine pasife alındı.'
            if result.get('reason') == 'related_records'
            else 'Eğitmen pasife alındı.'
        )
        return Response({
            'message': message,
            'deactivated': True,
            'reason': result.get('reason'),
            'instructor': InstructorListSerializer(result['instructor']).data,
        }, status=status.HTTP_200_OK)


class ForcePasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        new_password = request.data.get('new_password') or request.data.get('password')
        if not new_password:
            return Response({'error': 'Yeni şifre alanı boş bırakılamaz.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_force_password_change(user=request.user, new_password=new_password)
        except AccountServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'success': True,
            'must_change_password': False,
            'message': 'Şifreniz başarıyla kriptolanarak güncellendi. Artık yeni şifrenizle giriş yapabilirsiniz.',
        }, status=status.HTTP_200_OK)
