import logging

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminOrInstructorRole

from ..selectors import (
    admin_exam_detail_get,
    admin_exam_list_queryset,
    admin_question_get,
    admin_question_pool_queryset,
)
from ..serializers import (
    AdminExamListSerializer,
    serialize_admin_question,
    serialize_student_question,
)
from ..services import (
    ExamServiceError,
    admin_or_instructor_assign_exam,
    exam_create,
    exam_delete,
    exam_toggle_publish_status,
    exam_update,
    question_create,
    question_delete,
    question_update,
)


logger = logging.getLogger(__name__)


class AdminQuestionPoolView(APIView):
    permission_classes = [IsAdminOrInstructorRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        try:
            queryset = admin_question_pool_queryset(
                user=request.user,
                level=request.query_params.get('level'),
                is_reading=request.query_params.get('is_reading'),
                question_type=request.query_params.get('question_type'),
                language=request.query_params.get('language'),
                search=request.query_params.get('search'),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        data = [serialize_admin_question(q, request, include_level_id=True) for q in queryset]
        return Response(data, status=status.HTTP_200_OK)

    def post(self, request):
        try:
            question = question_create(
                actor=request.user,
                data=request.data,
                files=request.FILES,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)
        except Exception:
            logger.exception('Soru oluşturulurken beklenmeyen bir hata oluştu.')
            return Response(
                {'error': 'Sunucu tarafında beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {'status': 'success', 'question_id': question.id},
            status=status.HTTP_201_CREATED,
        )


class AdminQuestionDetailView(APIView):
    permission_classes = [IsAdminOrInstructorRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, question_id):
        try:
            question = admin_question_get(
                question_id=question_id,
                user=request.user,
                error_message='Yetkisiz islem. Sadece kendi dilinize ait sorulari goruntuleyebilirsiniz.',
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(serialize_admin_question(question, request, include_level_id=True), status=status.HTTP_200_OK)

    def put(self, request, question_id):
        try:
            question = question_update(
                actor=request.user,
                question_id=question_id,
                data=request.data,
                files=request.FILES,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(serialize_admin_question(question, request, include_level_id=True), status=status.HTTP_200_OK)

    def patch(self, request, question_id):
        return self.put(request, question_id)

    def delete(self, request, question_id):
        try:
            question_delete(actor=request.user, question_id=question_id)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminExamListView(APIView):
    permission_classes = [IsAdminOrInstructorRole]

    def get(self, request):
        try:
            queryset = admin_exam_list_queryset(
                user=request.user,
                language=request.query_params.get('language'),
                search=request.query_params.get('search'),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        serializer = AdminExamListSerializer(queryset, many=True)
        response = Response(serializer.data, status=status.HTTP_200_OK)
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        return response

    def post(self, request):
        try:
            exam = exam_create(actor=request.user, data=request.data)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)
        except Exception:
            logger.exception('Sınav oluşturulurken beklenmeyen bir hata oluştu.')
            return Response(
                {'error': 'Sunucu tarafında beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {'status': 'success', 'exam_id': exam.id},
            status=status.HTTP_201_CREATED,
        )


class ToggleExamStatusView(APIView):
    permission_classes = [IsAdminOrInstructorRole]

    def post(self, request, exam_id):
        try:
            exam = exam_toggle_publish_status(actor=request.user, exam_id=exam_id)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response({
            'status': 'success',
            'exam_id': exam.id,
            'is_published': exam.is_published,
            'message': f"Sınav {'yayına alındı' if exam.is_published else 'taslağa çekildi'}.",
        }, status=status.HTTP_200_OK)


class AdminExamDetailView(APIView):
    permission_classes = [IsAdminOrInstructorRole]

    def get(self, request, exam_id):
        try:
            exam, questions = admin_exam_detail_get(exam_id=exam_id, user=request.user)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        exam_info = {
            'id': exam.id,
            'title': exam.title,
            'exam_type': exam.exam_type,
            'exam_type_display': exam.get_exam_type_display(),
            'language': exam.language,
            'duration': exam.duration,
            'passing_score': exam.passing_score,
            'total_questions': exam.total_questions,
            'level': exam.level.ad if exam.level else None,
        }
        return Response({
            'exam': exam_info,
            'message': None,
            'questions': [
                serialize_admin_question(q, request, include_level_id=False)
                for q in questions
            ],
        }, status=status.HTTP_200_OK)

    def patch(self, request, exam_id):
        try:
            exam = exam_update(actor=request.user, exam_id=exam_id, data=request.data)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(
            {
                'status': 'success',
                'message': 'Sınav bilgileri güncellendi.',
                'exam': AdminExamListSerializer(exam).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, exam_id):
        try:
            exam_delete(actor=request.user, exam_id=exam_id)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminAssignExamView(APIView):
    permission_classes = [IsAdminOrInstructorRole]

    def post(self, request):
        try:
            assignment = admin_or_instructor_assign_exam(
                actor=request.user,
                tc_pasaport_no=request.data.get('tc_pasaport_no'),
                exam_id=request.data.get('exam_id'),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(
            {
                'status': 'success',
                'message': f'Sinav basariyla atandi: {assignment.exam.title}',
                'assignment_id': assignment.id,
                'exam_title': assignment.exam.title,
            },
            status=status.HTTP_201_CREATED,
        )
