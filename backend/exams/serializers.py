from rest_framework import serializers

from .selectors import normalize_exam_type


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
    if question.audio_file:
        url = question.audio_file.url
        data['audio_file'] = request.build_absolute_uri(url) if request else url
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
    if question.audio_file:
        item['audio_file'] = (
            request.build_absolute_uri(question.audio_file.url)
            if request
            else question.audio_file.url
        )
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
        'audio_file': (
            request.build_absolute_uri(question.audio_file.url)
            if question.audio_file and request
            else (question.audio_file.url if question.audio_file else None)
        ),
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
