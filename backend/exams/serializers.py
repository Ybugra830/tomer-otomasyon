from django.urls import reverse
from rest_framework import serializers

from .level_rules import resolve_passing_score
from .selectors import MODULE_ORDER, normalize_exam_type


def _question_audio_url(question, request=None):
    if not question.audio_file or not question.audio_file.name:
        return None
    url = reverse('question-audio-stream', kwargs={'question_id': question.id})
    return request.build_absolute_uri(url) if request else url


def serialize_student_question(question, request=None):
    data = {
        'id': question.id,
        'language': question.language,
        'text': question.text,
        'question_type': question.question_type,
        'is_reading': question.is_reading,
        'option_a': question.option_a,
        'option_b': question.option_b,
        'option_c': question.option_c,
        'option_d': question.option_d,
    }
    if question.is_reading and question.reading_text:
        data['reading_text'] = question.reading_text
    audio_url = _question_audio_url(question, request)
    if audio_url:
        data['audio_file'] = audio_url
    return data


def serialize_static_exam_question(question, request=None):
    item = {
        'id': question.id,
        'text': question.text,
        'question_type': question.question_type,
        'is_reading': question.is_reading,
        'option_a': question.option_a,
        'option_b': question.option_b,
        'option_c': question.option_c,
        'option_d': question.option_d,
    }
    if question.is_reading and question.reading_text:
        item['reading_text'] = question.reading_text
    audio_url = _question_audio_url(question, request)
    if audio_url:
        item['audio_file'] = audio_url
    return item


def serialize_admin_question(question, request=None, *, include_level_id=True):
    item = {
        'id': question.id,
        'language': question.language,
        'text': question.text,
        'question_type': question.question_type,
        'level_ad': question.level.ad if question.level else None,
        'is_reading': question.is_reading,
        'reading_text': question.reading_text,
        'correct_answer': question.correct_answer,
        'option_a': question.option_a,
        'option_b': question.option_b,
        'option_c': question.option_c,
        'option_d': question.option_d,
        'audio_file': _question_audio_url(question, request),
    }
    if include_level_id:
        item['level'] = question.level.id if question.level else None
    return item


class AdminExamListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    exam_type = serializers.CharField(read_only=True)
    exam_type_display = serializers.CharField(source='get_exam_type_display', read_only=True)
    language = serializers.CharField(read_only=True)
    level = serializers.SerializerMethodField()
    passing_score = serializers.IntegerField(read_only=True)
    total_questions = serializers.IntegerField(read_only=True)
    duration = serializers.IntegerField(read_only=True)
    is_published = serializers.BooleanField(read_only=True)

    def get_level(self, obj):
        return obj.level.ad if obj.level else None


class StudentPendingAssignmentSerializer(serializers.Serializer):
    assignment_id = serializers.IntegerField(source='id', read_only=True)
    exam_id = serializers.IntegerField(source='exam.id', read_only=True)
    exam_type = serializers.CharField(source='exam.exam_type', read_only=True)
    title = serializers.CharField(source='exam.title', read_only=True)
    duration = serializers.IntegerField(source='exam.duration', read_only=True)
    status = serializers.CharField(read_only=True)
    assigned_at = serializers.SerializerMethodField()

    def get_assigned_at(self, obj):
        return obj.assigned_at.isoformat()


class StudentAvailableAssignmentSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    exam = serializers.SerializerMethodField()

    def get_exam(self, obj):
        exam = obj.exam
        return {
            'id': exam.id,
            'title': exam.title,
            'duration': exam.duration,
            'total_questions': exam.total_questions,
            'exam_type': normalize_exam_type(exam),
        }


class InstructorPendingWritingSerializer(serializers.Serializer):
    answer_id = serializers.IntegerField(source='id', read_only=True)
    student_name = serializers.SerializerMethodField()
    student_username = serializers.CharField(source='student.username', read_only=True)
    exam_title = serializers.CharField(source='exam.title', read_only=True)
    exam_language = serializers.CharField(source='exam.language', read_only=True)
    question_text = serializers.CharField(source='question.text', read_only=True)
    question_type = serializers.CharField(source='question.question_type', read_only=True)
    text_answer = serializers.CharField(read_only=True)

    def get_student_name(self, obj):
        return f'{obj.student.first_name} {obj.student.last_name}'.strip() or obj.student.username


def serialize_assignment_review(assignment, questions, answers_by_qid, writing_subs_by_qid=None, request=None):
    """Tamamlanmış öğrenci sınav atamasının soru bazlı detaylı analiz çıktısını üretir."""
    writing_subs_by_qid = writing_subs_by_qid or {}
    exam = assignment.exam
    serialized_questions = []

    correct_count = 0
    wrong_count = 0
    unanswered_count = 0
    writing_count = 0

    for idx, question in enumerate(questions, start=1):
        module = exam.exam_type if exam.exam_type in MODULE_ORDER else question.question_type
        is_writing = module == 'WRITING' or not question.correct_answer
        answer = answers_by_qid.get(question.id)
        writing_sub = writing_subs_by_qid.get(question.id)

        options = {
            'A': question.option_a,
            'B': question.option_b,
            'C': question.option_c,
            'D': question.option_d,
        }

        base_item = {
            'question_id': question.id,
            'order': idx,
            'question_type': question.question_type,
            'text': question.text,
            'is_reading': question.is_reading,
            'reading_text': question.reading_text if question.is_reading else None,
            'is_writing': is_writing,
            'options': {k: v for k, v in options.items() if v},
        }

        if is_writing:
            writing_count += 1
            student_text = (
                (answer.text_answer if answer and answer.text_answer is not None else None)
                or (writing_sub.user_text if writing_sub else None)
                or ''
            )
            instructor_score = (
                answer.score
                if (answer is not None and answer.score is not None)
                else (writing_sub.score if writing_sub is not None else None)
            )
            instructor_feedback = answer.instructor_feedback if answer is not None else ''
            if not student_text.strip():
                q_status = 'UNANSWERED'
                q_is_correct = None
            elif instructor_score is not None:
                q_status = 'GRADED'
                q_is_correct = bool(answer.is_correct) if answer is not None else (float(instructor_score) >= resolve_passing_score(exam))
            else:
                q_status = 'PENDING_GRADE'
                q_is_correct = None

            base_item.update({
                'student_answer': None,
                'student_answer_text': None,
                'correct_answer': None,
                'correct_answer_text': None,
                'student_text': student_text,
                'instructor_score': round(float(instructor_score), 2) if instructor_score is not None else None,
                'instructor_feedback': instructor_feedback,
                'is_correct': q_is_correct,
                'status': q_status,
            })
        else:
            selected = (
                answer.selected_option.strip().upper()
                if (answer and answer.selected_option)
                else None
            )
            correct_ans = (
                question.correct_answer.strip().upper()
                if question.correct_answer
                else None
            )
            if not selected:
                unanswered_count += 1
                q_is_correct = False
                q_status = 'UNANSWERED'
            elif correct_ans and selected == correct_ans:
                correct_count += 1
                q_is_correct = True
                q_status = 'CORRECT'
            else:
                wrong_count += 1
                q_is_correct = False
                q_status = 'WRONG'

            base_item.update({
                'student_answer': selected,
                'student_answer_text': options.get(selected) if selected else None,
                'correct_answer': correct_ans,
                'correct_answer_text': options.get(correct_ans) if correct_ans else None,
                'student_text': None,
                'instructor_score': None,
                'instructor_feedback': '',
                'is_correct': q_is_correct,
                'status': q_status,
            })

        serialized_questions.append(base_item)

    total_questions = len(serialized_questions)
    return {
        'assignment_id': assignment.id,
        'exam_id': exam.id,
        'exam_title': exam.title,
        'exam_type': exam.exam_type,
        'status': assignment.status,
        'achieved_score': round(float(assignment.achieved_score), 2) if assignment.achieved_score is not None else None,
        'passing_score': resolve_passing_score(exam),
        'assigned_at': assignment.assigned_at.isoformat() if assignment.assigned_at else None,
        'completed_at': assignment.completed_at.isoformat() if assignment.completed_at else None,
        'summary': {
            'total_questions': total_questions,
            'correct_count': correct_count,
            'wrong_count': wrong_count,
            'unanswered_count': unanswered_count,
            'writing_count': writing_count,
        },
        'questions': serialized_questions,
    }
