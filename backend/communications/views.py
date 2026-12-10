from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole, IsInstructorRole, IsStudentRole
from tomer_core.pagination import AdminStandardPagination

from .selectors import (
    announcement_list_for_admin,
    announcement_list_for_instructor,
    announcement_list_for_student,
)
from .serializers import (
    AdminAnnouncementCreateSerializer,
    AdminAnnouncementSerializer,
    InstructorAnnouncementCreateSerializer,
    InstructorAnnouncementSerializer,
    StudentAnnouncementSerializer,
)
from .services import (
    CommunicationServiceError,
    announcement_create_by_admin,
    announcement_create_by_instructor,
    announcement_delete_by_admin,
    announcement_delete_by_instructor,
)


class AdminAnnouncementListCreateView(APIView):
    permission_classes = [IsAdminRole]
    pagination_class = AdminStandardPagination

    def get(self, request):
        queryset = announcement_list_for_admin(
            target_role=request.query_params.get('target_role'),
            priority=request.query_params.get('priority'),
        )
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AdminAnnouncementSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = AdminAnnouncementCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        announcement = announcement_create_by_admin(
            admin_user=request.user,
            **serializer.validated_data,
        )
        output = AdminAnnouncementSerializer(announcement)
        return Response(
            {
                'message': 'Sistem duyurusu başarıyla yayınlandı.',
                **output.data,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminAnnouncementDeleteView(APIView):
    permission_classes = [IsAdminRole]

    def delete(self, request, announcement_id):
        try:
            announcement_delete_by_admin(
                admin_user=request.user,
                announcement_id=announcement_id,
            )
        except CommunicationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response(status=status.HTTP_204_NO_CONTENT)


class InstructorAnnouncementView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request):
        announcements = announcement_list_for_instructor(user=request.user)
        serializer = InstructorAnnouncementSerializer(announcements, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = InstructorAnnouncementCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        announcement = announcement_create_by_instructor(
            instructor_user=request.user,
            **serializer.validated_data,
        )
        output = InstructorAnnouncementSerializer(announcement)
        return Response(
            {
                'message': 'Duyuru başarıyla oluşturuldu.',
                **output.data,
            },
            status=status.HTTP_201_CREATED,
        )


class InstructorAnnouncementDeleteView(APIView):
    permission_classes = [IsInstructorRole]

    def delete(self, request, announcement_id):
        try:
            announcement_delete_by_instructor(
                instructor_user=request.user,
                announcement_id=announcement_id,
            )
        except CommunicationServiceError as exc:
            return Response({'error': str(exc)}, status=exc.status_code)

        return Response(status=status.HTTP_204_NO_CONTENT)


class StudentAnnouncementView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        announcements = announcement_list_for_student(user=request.user)
        serializer = StudentAnnouncementSerializer(announcements, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentNotificationCountView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        announcements = announcement_list_for_student(user=request.user)
        total_count = announcements.count()
        latest = announcements.first()
        latest_id = latest.id if latest is not None else 0
        return Response({'total_count': total_count, 'latest_id': latest_id}, status=status.HTTP_200_OK)
