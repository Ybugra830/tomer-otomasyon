import json

from django.db import transaction

from api.models import Seviye

from ..models import LevelExam, Question
from ..selectors import (
    instructor_branch_get,
    instructor_can_access_object,
    is_admin_user,
)
from .exceptions import ExamNotFoundError, ExamPermissionError, ExamServiceError


def _resolve_level(level_input):
    """Metin ('B1') veya sayisal ID gelebilir, her ikisini de Seviye nesnesine cevirir."""
    if level_input is None:
        return None
    if isinstance(level_input, str) and not level_input.isdigit():
        obj = Seviye.objects.filter(ad__iexact=level_input.strip()).first()
        if not obj:
            obj = Seviye.objects.first()
        return obj
    return Seviye.objects.filter(id=level_input).first()


@transaction.atomic
def question_create(*, actor, data, files=None):
    actor_is_admin = is_admin_user(actor)
    user_type = getattr(actor, 'user_type', None)
    if not actor_is_admin and user_type != 'INSTRUCTOR':
        raise ExamPermissionError('Yetkiniz yok.')

    level_obj = _resolve_level(data.get('level'))
    if not level_obj:
        raise ExamServiceError('Seviye bulunamadi. Lutfen gecerli bir seviye secin (A1-C2).')

    text = str(data.get('text') or '').strip()
    if not text:
        raise ExamServiceError('Soru metni bos birakilamaz.')

    question_type = str(data.get('question_type') or 'GRAMMAR').upper()

    is_reading = data.get('is_reading', False)
    if isinstance(is_reading, str):
        is_reading = is_reading.lower() in ('true', '1', 'yes')

    needs_options = question_type not in ('WRITING', 'SPEAKING')
    option_a = (data.get('option_a') or '').strip()
    option_b = (data.get('option_b') or '').strip()
    option_c = (data.get('option_c') or '').strip()
    option_d = (data.get('option_d') or '').strip()
    correct_answer = (data.get('correct_answer') or '').strip().upper()

    if needs_options:
        if not all([option_a, option_b, option_c, option_d]):
            raise ExamServiceError('Tum siklar doldurulmalidir (A, B, C, D).')
        if correct_answer not in ('A', 'B', 'C', 'D'):
            raise ExamServiceError('Dogru cevap A, B, C veya D olmalidir.')
    else:
        option_a = option_a or None
        option_b = option_b or None
        option_c = option_c or None
        option_d = option_d or None
        correct_answer = correct_answer if correct_answer in ('A', 'B', 'C', 'D') else None

    reading_text = data.get('reading_text', '') or ''
    audio_file = files.get('audio_file') if files else None

    if not actor_is_admin:
        final_language = instructor_branch_get(user=actor)
        if final_language is None:
            raise ExamPermissionError('Eğitmen branşı bulunamadı.')
    else:
        final_language = data.get('language') or 'turkce'

    return Question.objects.create(
        level=level_obj,
        language=final_language,
        text=text,
        question_type=question_type,
        is_reading=is_reading,
        reading_text=reading_text,
        audio_file=audio_file,
        option_a=option_a,
        option_b=option_b,
        option_c=option_c,
        option_d=option_d,
        correct_answer=correct_answer,
    )


@transaction.atomic
def question_delete(*, actor, question_id):
    question = Question.objects.filter(id=question_id).first()
    if question is None:
        raise ExamNotFoundError('Soru bulunamadı.')
    if not instructor_can_access_object(obj=question, user=actor):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sorulari silebilirsiniz.'
        )
    question.delete()


@transaction.atomic
def exam_create(*, actor, data):
    actor_is_admin = is_admin_user(actor)
    user_type = getattr(actor, 'user_type', None)
    if not actor_is_admin and user_type != 'INSTRUCTOR':
        raise ExamPermissionError('Yetkiniz yok.')

    level_input = data.get('level')
    exam_type = data.get('exam_type', 'PLACEMENT')
    level_obj = None
    if level_input and level_input != 'ALL':
        level_obj = _resolve_level(level_input)

    questions_data = data.get('question_ids', data.get('questions', []))
    if isinstance(questions_data, str):
        try:
            questions_data = json.loads(questions_data)
        except (json.JSONDecodeError, ValueError):
            questions_data = []

    total_q = len(questions_data) if questions_data else data.get('random_question_count', 20)
    duration_val = data.get('duration')
    duration = int(duration_val) if duration_val else 60
    passing_score_val = data.get('passing_score')
    passing_score = int(passing_score_val) if passing_score_val else 60

    if not actor_is_admin:
        final_language = instructor_branch_get(user=actor)
        if final_language is None:
            raise ExamPermissionError('Eğitmen branşı bulunamadı.')
    else:
        final_language = data.get('language') or 'turkce'

    exam = LevelExam.objects.create(
        title=data.get('title', 'Isimsiz Sinav'),
        exam_type=exam_type,
        language=final_language,
        level=level_obj,
        passing_score=passing_score,
        duration=duration,
        total_questions=total_q,
    )

    if questions_data:
        existing_questions = Question.objects.filter(id__in=questions_data)
        if not actor_is_admin:
            existing_questions = existing_questions.filter(language=final_language)
        exam.questions.set(existing_questions)

    return exam


@transaction.atomic
def exam_toggle_publish_status(*, actor, exam_id):
    exam = LevelExam.objects.filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sınav bulunamadı.')
    if not instructor_can_access_object(obj=exam, user=actor):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sinavlari yonetebilirsiniz.'
        )

    exam.is_published = not exam.is_published
    exam.save(update_fields=['is_published'])
    return exam
