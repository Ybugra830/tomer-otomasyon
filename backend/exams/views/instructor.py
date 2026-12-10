import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsInstructorRole

from ..selectors import (
    instructor_pending_writing_answers_queryset,
    instructor_student_evaluation_summary_get,
)
from ..serializers import InstructorPendingWritingSerializer
from ..services import (
    ExamServiceError,
    instructor_assign_exams,
    instructor_grade_writing,
    instructor_level_up_student,
    instructor_save_level_evaluation,
)


logger = logging.getLogger(__name__)


class InstructorAssignExamsView(APIView):
    permission_classes = [IsInstructorRole]

    def post(self, request):
        try:
            assigned_count = instructor_assign_exams(
                instructor=request.user,
                student_id=request.data.get('student_id'),
                exam_ids=request.data.get('exam_ids', []),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)
        except Exception:
            logger.exception('Eğitmen sınav ataması sırasında beklenmeyen hata oluştu.')
            return Response(
                {'error': 'Atama sırasında beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {
                'status': 'success',
                'message': f'{assigned_count} sınav başarıyla atandı.',
            },
            status=status.HTTP_201_CREATED,
        )


class InstructorLevelUpStudentView(APIView):
    permission_classes = [IsInstructorRole]

    def post(self, request):
        try:
            new_level = instructor_level_up_student(
                instructor=request.user,
                student_id=request.data.get('student_id'),
                new_level=request.data.get('new_level'),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(
            {
                'status': 'success',
                'message': f'Öğrenci seviyesi {new_level} kuruna yükseltildi.',
            },
            status=status.HTTP_200_OK,
        )


class InstructorStudentEvaluationDetailView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request, student_id):
        try:
            summary = instructor_student_evaluation_summary_get(
                instructor=request.user,
                student_id=student_id,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(summary, status=status.HTTP_200_OK)

    def post(self, request, student_id):
        try:
            evaluation = instructor_save_level_evaluation(
                instructor=request.user,
                student_id=student_id,
                payload=request.data,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(
            {
                'status': 'success',
                'message': 'Karne kaydedildi ve öğrenci seviyesi güncellendi.',
                'evaluation_id': evaluation.id,
                'evaluated_level': evaluation.evaluated_level,
                'average_score': evaluation.average_score,
                'is_passed': evaluation.is_passed,
                'assigned_new_level': evaluation.assigned_new_level,
            },
            status=status.HTTP_201_CREATED,
        )


class InstructorPendingSubmissionsView(APIView):
    permission_classes = [IsInstructorRole]

    def get(self, request):
        try:
            instructor_branch, pending_answers = instructor_pending_writing_answers_queryset(
                instructor=request.user,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        answers = list(pending_answers)
        logger.info(
            '[INSTRUCTOR_PENDING] instructor=%s branch=%s count=%s',
            request.user.username,
            instructor_branch,
            len(answers),
        )
        serializer = InstructorPendingWritingSerializer(answers, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class InstructorSubmitGradeView(APIView):
    permission_classes = [IsInstructorRole]

    def post(self, request):
        try:
            result = instructor_grade_writing(
                instructor=request.user,
                answer_id=request.data.get('answer_id'),
                is_writing_successful=request.data.get('is_writing_successful'),
                score=request.data.get('score'),
                feedback=request.data.get('feedback') or request.data.get('instructor_notes') or '',
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)
        except Exception:
            logger.exception('Öğrenci yazma değerlendirmesi sırasında beklenmeyen hata oluştu.')
            return Response(
                {'error': 'Profil güncellenirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(result, status=status.HTTP_200_OK)
