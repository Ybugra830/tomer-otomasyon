import logging
import mimetypes
from pathlib import Path

from django.http import FileResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPasswordChangeCompleted, IsStudentRole

from ..selectors import (
    question_audio_for_user_get,
    static_exam_questions_for_user_get,
    student_active_assignment_for_exam_get,
    student_available_assignments_queryset,
    student_completed_assignment_review_get,
    student_own_evaluations_data_get,
    student_pending_assignments_queryset,
)
from ..serializers import (
    StudentAvailableAssignmentSerializer,
    StudentPendingAssignmentSerializer,
    serialize_assignment_review,
    serialize_static_exam_question,
)
from ..services import ExamServiceError, static_exam_submit


logger = logging.getLogger(__name__)


def _apply_no_cache_headers(response):
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    return response


class StudentPendingExamsView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        assignments = student_pending_assignments_queryset(student=request.user)
        serializer = StudentPendingAssignmentSerializer(assignments, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentAssignedExamsView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        try:
            request.user.refresh_from_db()
            assignments = student_available_assignments_queryset(student=request.user)
            serializer = StudentAvailableAssignmentSerializer(assignments, many=True)
            return _apply_no_cache_headers(
                Response(serializer.data, status=status.HTTP_200_OK)
            )
        except Exception:
            logger.exception('Öğrenci dashboard sınavları yüklenemedi.')
            return Response(
                {'detail': 'Sınav bilgileri şu anda yüklenemiyor. Lütfen tekrar deneyin.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class StudentOwnEvaluationListView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        results = student_own_evaluations_data_get(student=request.user)
        return _apply_no_cache_headers(Response(results, status=status.HTTP_200_OK))


class StudentAssignmentReviewView(APIView):
    """Öğrencinin yalnızca kendi tamamlanmış (TAMAMLANDI) sınavı için soru bazlı analiz ucu."""

    permission_classes = [IsStudentRole]

    def get(self, request, assignment_id):
        try:
            assignment, questions, answers_by_qid, writing_subs_by_qid = (
                student_completed_assignment_review_get(
                    student=request.user,
                    assignment_id=assignment_id,
                )
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        payload = serialize_assignment_review(
            assignment,
            questions,
            answers_by_qid,
            writing_subs_by_qid=writing_subs_by_qid,
            request=request,
        )
        return _apply_no_cache_headers(Response(payload, status=status.HTTP_200_OK))


class GetStaticExamQuestionsView(APIView):
    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def get(self, request, exam_id):
        try:
            exam, questions = static_exam_questions_for_user_get(
                exam_id=exam_id,
                user=request.user,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        active_assignment = student_active_assignment_for_exam_get(
            student=request.user,
            exam_id=exam.id,
        )

        return Response({
            'assignment_id': active_assignment.id if active_assignment else None,
            'exam': {
                'id': exam.id,
                'title': exam.title,
                'duration': exam.duration,
                'total_questions': exam.total_questions,
                'exam_type': exam.exam_type,
            },
            'questions': [
                serialize_static_exam_question(question, request)
                for question in questions
            ],
        }, status=status.HTTP_200_OK)


class SubmitStaticExamView(APIView):
    permission_classes = [IsStudentRole]

    def post(self, request, exam_id, assignment_id=None):
        try:
            result = static_exam_submit(
                student=request.user,
                exam_id=exam_id,
                raw_answers=request.data.get('answers', []),
                assignment_id=assignment_id,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)
        except Exception:
            logger.exception(
                '[SUBMIT_EXAM] Cevap kaydı başarısız. student=%s exam=%s',
                request.user.username,
                exam_id,
            )
            return Response(
                {'error': 'Cevaplar kaydedilirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(result, status=status.HTTP_200_OK)


class QuestionAudioStreamView(APIView):
    """Dinleme sorusu ses dosyasını yalnızca yetkili öğrenci/eğitmen/yöneticiye sunar."""

    permission_classes = [IsAuthenticated, IsPasswordChangeCompleted]

    def get(self, request, question_id):
        try:
            question = question_audio_for_user_get(
                user=request.user,
                question_id=question_id,
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        try:
            file_handle = question.audio_file.open('rb')
        except (FileNotFoundError, OSError):
            return Response(
                {'error': 'Ses dosyası depolama alanında bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        filename = Path(question.audio_file.name).name or f'question_{question.id}.mp3'
        content_type, _ = mimetypes.guess_type(filename)
        return FileResponse(
            file_handle,
            as_attachment=False,
            filename=filename,
            content_type=content_type or 'audio/mpeg',
        )
