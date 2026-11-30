from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStudentRole

from ..serializers import serialize_student_question
from ..services import (
    ExamServiceError,
    adaptive_answer_submit,
    adaptive_exam_result_get,
    adaptive_exam_start,
)


class StartAdaptiveExamView(APIView):
    permission_classes = [IsStudentRole]

    def post(self, request):
        try:
            result = adaptive_exam_start(student=request.user)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        session = result['session']
        exam = result['exam']
        question = result['question']
        return Response(
            {
                'session_id': session.id,
                'current_level': session.current_level.ad,
                'question_counter': session.question_counter,
                'current_question': serialize_student_question(question, request),
                'duration': exam.duration,
                'total_questions': exam.total_questions,
            },
            status=status.HTTP_201_CREATED if result['created'] else status.HTTP_200_OK,
        )


class SubmitAnswerAndGetNextView(APIView):
    permission_classes = [IsStudentRole]

    def post(self, request):
        try:
            result = adaptive_answer_submit(
                student=request.user,
                session_id=request.data.get('session_id'),
                question_id=request.data.get('question_id'),
                selected_option=request.data.get('selected_option', ''),
            )
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        if result['status'] == 'completed':
            return Response(result, status=status.HTTP_200_OK)

        next_question = result.pop('next_question')
        result['current_question'] = serialize_student_question(next_question, request)
        return Response(result, status=status.HTTP_200_OK)


class GetExamResultView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request, session_id):
        try:
            data = adaptive_exam_result_get(student=request.user, session_id=session_id)
        except ExamServiceError as exc:
            return Response(exc.to_response_data(), status=exc.status_code)

        return Response(data, status=status.HTTP_200_OK)
