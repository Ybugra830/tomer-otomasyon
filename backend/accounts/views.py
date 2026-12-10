import logging
import mimetypes
from pathlib import Path

from django.db import IntegrityError
from django.http import FileResponse
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import CustomUser, InstructorProfile
from accounts.permissions import IsAdminRole, IsPasswordChangeCompleted, IsStudentRole, _is_admin
from accounts.selectors import (
    authenticated_user_profile_data_get,
    instructor_get_by_id,
    instructor_list_queryset,
    resolve_student_approval_status,
    student_user_with_profile_get,
)
from accounts.serializers import (
    ForcePasswordChangeSerializer,
    InstructorCreateSerializer,
    InstructorListSerializer,
    InstructorUpdateSerializer,
    LogoutSerializer,
    StudentProfileUpdateSerializer,
    StudentRegisterSerializer,
)
from accounts.services import (
    AccountServiceError,
    instructor_create,
    instructor_delete,
    instructor_reset_password,
    instructor_update,
    student_delete,
    student_profile_update,
    student_register,
    user_force_password_change,
    user_logout,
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


class LogoutView(APIView):
    """Oturumdaki kullanıcının refresh token'ını SimpleJWT blacklist'ine alarak iptal eder."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        if not serializer.is_valid():
            first_error = 'Çıkış işlemi için geçerli bir refresh token gereklidir.'
            for field_errors in serializer.errors.values():
                if isinstance(field_errors, list) and field_errors:
                    first_error = str(field_errors[0])
                    break
            return Response(
                {'detail': first_error, 'error': first_error},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user_logout(
                user=request.user,
                refresh_token=serializer.validated_data['refresh'],
            )
        except AccountServiceError as exc:
            return Response(
                {'detail': str(exc), 'error': str(exc)},
                status=exc.status_code,
            )

        return Response(
            {'detail': 'Oturum başarıyla sonlandırıldı.', 'message': 'Oturum başarıyla sonlandırıldı.'},
            status=status.HTTP_200_OK,
        )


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
                language=validated.get('language', 'turkce'),
                level=validated.get('level', 'A1'),
                identity_document=validated.get('identify_document'),
                started_at=validated.get('started_at'),
                participant_code=validated.get('participant_code', ''),
                condition=validated.get('condition', 'B'),
                task_set=validated.get('task_set', ''),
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
                'detail': 'Başvurunuz alındı, yönetici onayından sonra giriş yapabilirsiniz.',
                'message': 'Başvurunuz alındı, yönetici onayından sonra giriş yapabilirsiniz.',
                'approval_status': profile.approval_status,
            },
            status=status.HTTP_201_CREATED,
        )


class StudentProfileUpdateView(APIView):
    """Öğrenci, izin verilen profil bilgilerini ve belgelerini günceller."""
    permission_classes = [IsStudentRole]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request):
        serializer = StudentProfileUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            first_error = 'Profil bilgilerinizi kontrol ediniz.'
            for field_errors in serializer.errors.values():
                if isinstance(field_errors, list) and field_errors:
                    first_error = str(field_errors[0])
                    break
            return Response(
                {'error': first_error, 'detail': first_error, 'errors': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            student_profile_update(user=request.user, validated_data=serializer.validated_data)
        except AccountServiceError as exc:
            return Response({'error': str(exc), 'detail': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Profiliniz başarıyla güncellendi.',
            'detail': 'Profiliniz başarıyla güncellendi.',
        }, status=status.HTTP_200_OK)


class StudentDocumentDownloadView(APIView):
    """Öğrenci kimlik veya indirim belgesini yalnızca belge sahibi öğrenciye veya ADMIN'e sunar."""
    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def get(self, request, student_id, doc_type):
        if doc_type not in ('identity', 'discount'):
            return Response({'error': 'Geçersiz belge türü.'}, status=status.HTTP_400_BAD_REQUEST)

        if not _is_admin(request.user) and request.user.id != student_id:
            return Response({'error': 'Bu belgeye erişim yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        student = student_user_with_profile_get(student_id=student_id)
        profile = getattr(student, 'student_profile', None) if student is not None else None
        if profile is None:
            return Response({'error': 'Öğrenci profili bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        file_field = profile.identity_document if doc_type == 'identity' else profile.discount_document
        if not file_field or not file_field.name:
            return Response({'error': 'Belge bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        try:
            file_handle = file_field.open('rb')
        except (FileNotFoundError, OSError):
            return Response(
                {'error': 'Belge depolama alanında bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        filename = Path(file_field.name).name or f'{doc_type}_{student_id}'
        content_type, _ = mimetypes.guess_type(filename)
        return FileResponse(
            file_handle,
            as_attachment=False,
            filename=filename,
            content_type=content_type or 'application/octet-stream',
        )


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

        if user and user.user_type == 'INSTRUCTOR' and user.check_password(password):
            if not user.is_active:
                return Response({
                    'detail': 'Hesabınız pasife alınmıştır. Lütfen yönetici ile iletişime geçiniz.',
                    'error': 'Hesabınız pasife alınmıştır. Lütfen yönetici ile iletişime geçiniz.',
                }, status=status.HTTP_401_UNAUTHORIZED)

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


class InstructorResetPasswordView(APIView):
    """Süper Admin: Şifresini unutan eğitmen için tek seferlik yeni geçici şifre üretir."""

    permission_classes = [IsAdminRole]

    def post(self, request, instructor_id):
        try:
            instructor, temporary_password = instructor_reset_password(
                admin_user=request.user,
                instructor_id=instructor_id,
            )
        except AccountServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response({
            'message': 'Eğitmen için yeni tek seferlik geçici şifre oluşturuldu.',
            'instructor': InstructorListSerializer(instructor).data,
            'temporary_password': temporary_password,
            'must_change_password': instructor.must_change_password,
        }, status=status.HTTP_200_OK)


class ForcePasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = ForcePasswordChangeSerializer(data=request.data)
        if not serializer.is_valid():
            first_error = 'Yeni şifre güvenlik politikasına uygun olmalıdır.'
            for field_errors in serializer.errors.values():
                if isinstance(field_errors, list) and field_errors:
                    first_error = str(field_errors[0])
                    break
            return Response(
                {'error': first_error, 'detail': first_error, 'errors': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user_force_password_change(
                user=request.user,
                new_password=serializer.validated_data['new_password'],
            )
        except AccountServiceError as exc:
            return Response({'error': str(exc), 'detail': str(exc)}, status=exc.status_code)

        return Response({
            'success': True,
            'must_change_password': False,
            'message': 'Şifreniz başarıyla kriptolanarak güncellendi. Artık yeni şifrenizle giriş yapabilirsiniz.',
        }, status=status.HTTP_200_OK)


class AdminStudentDeleteView(APIView):
    """Süper Admin: Öğrenciyi ve ilişkili tüm kayıt/dosyalarını kalıcı olarak siler."""

    permission_classes = [IsAdminRole]

    def delete(self, request, student_id):
        try:
            student_delete(admin_user=request.user, student_id=student_id)
        except AccountServiceError as exc:
            return Response({'error': str(exc), 'detail': str(exc)}, status=exc.status_code)
        return Response(status=status.HTTP_204_NO_CONTENT)
