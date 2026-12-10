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
def question_update(*, actor, question_id, data, files=None):
    question = Question.objects.select_related('level').filter(id=question_id).first()
    if question is None:
        raise ExamNotFoundError('Soru bulunamadı.')
    if not instructor_can_access_object(obj=question, user=actor):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sorulari guncelleyebilirsiniz.'
        )

    if 'level' in data and data.get('level') not in (None, ''):
        level_obj = _resolve_level(data.get('level'))
        if not level_obj:
            raise ExamServiceError('Seviye bulunamadi. Lutfen gecerli bir seviye secin (A1-C2).')
        question.level = level_obj

    if 'text' in data:
        text = str(data.get('text') or '').strip()
        if not text:
            raise ExamServiceError('Soru metni bos birakilamaz.')
        question.text = text

    if 'question_type' in data and data.get('question_type') not in (None, ''):
        question.question_type = str(data.get('question_type')).strip().upper()

    if 'is_reading' in data:
        raw_is_reading = data.get('is_reading')
        if isinstance(raw_is_reading, str):
            question.is_reading = raw_is_reading.lower() in ('true', '1', 'yes')
        else:
            question.is_reading = bool(raw_is_reading)

    if 'reading_text' in data:
        question.reading_text = data.get('reading_text') or ''

    if files and files.get('audio_file'):
        question.audio_file = files.get('audio_file')

    for field in ('option_a', 'option_b', 'option_c', 'option_d', 'correct_answer'):
        if field in data:
            raw_val = (data.get(field) or '').strip()
            if field == 'correct_answer':
                raw_val = raw_val.upper()
            setattr(question, field, raw_val or None)

    needs_options = question.question_type not in ('WRITING', 'SPEAKING')
    if needs_options:
        if not all([question.option_a, question.option_b, question.option_c, question.option_d]):
            raise ExamServiceError('Tum siklar doldurulmalidir (A, B, C, D).')
        if question.correct_answer not in ('A', 'B', 'C', 'D'):
            raise ExamServiceError('Dogru cevap A, B, C veya D olmalidir.')
    else:
        question.option_a = None
        question.option_b = None
        question.option_c = None
        question.option_d = None
        question.correct_answer = None

    if is_admin_user(actor) and 'language' in data and data.get('language'):
        question.language = data.get('language')

    question.save()
    return question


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
    try:
        duration = int(duration_val) if duration_val not in (None, '') else 60
    except (TypeError, ValueError) as exc:
        raise ExamServiceError('Sınav süresi geçerli bir tam sayı olmalıdır.') from exc
    if duration <= 0:
        raise ExamServiceError('Sınav süresi 0 dakikanın üzerinde olmalıdır.')

    passing_score_val = data.get('passing_score')
    try:
        passing_score = int(passing_score_val) if passing_score_val not in (None, '') else 70
    except (TypeError, ValueError) as exc:
        raise ExamServiceError('Geçme barajı 0 ile 100 arasında bir tam sayı olmalıdır.') from exc
    if not 0 <= passing_score <= 100:
        raise ExamServiceError('Geçme barajı 0 ile 100 arasında olmalıdır.')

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

    if not exam.is_published:
        if exam.questions.count() == 0:
            if exam.exam_type == 'PLACEMENT':
                pool_qs = Question.objects.filter(language=exam.language)
                if exam.level_id:
                    pool_qs = pool_qs.filter(level_id=exam.level_id)
                if not pool_qs.exists():
                    raise ExamServiceError(
                        'Sorusu olmayan ve soru havuzunda uygun soru bulunmayan bir sınav yayına alınamaz.'
                    )
            else:
                raise ExamServiceError('Sorusu olmayan bir sınav yayına alınamaz.')

    exam.is_published = not exam.is_published
    exam.save(update_fields=['is_published'])
    return exam


@transaction.atomic
def exam_update(*, actor, exam_id, data):
    """Mevcut sınavın başlık, süre ve geçme notu alanlarını yetki sınırları içinde günceller."""
    exam = LevelExam.objects.select_related('level').filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sınav bulunamadı.')
    if not instructor_can_access_object(obj=exam, user=actor):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sinavlari guncelleyebilirsiniz.'
        )

    update_fields = []

    if 'title' in data:
        title = str(data.get('title') or '').strip()
        if not title:
            raise ExamServiceError('Sınav başlığı boş bırakılamaz.')
        exam.title = title
        update_fields.append('title')

    if 'duration' in data and data.get('duration') not in (None, ''):
        try:
            duration = int(data.get('duration'))
        except (TypeError, ValueError) as exc:
            raise ExamServiceError('Sınav süresi geçerli bir tam sayı olmalıdır.') from exc
        if duration <= 0:
            raise ExamServiceError('Sınav süresi 0 dakikanın üzerinde olmalıdır.')
        exam.duration = duration
        update_fields.append('duration')

    if 'passing_score' in data and data.get('passing_score') not in (None, ''):
        try:
            passing_score = int(data.get('passing_score'))
        except (TypeError, ValueError) as exc:
            raise ExamServiceError('Geçme barajı 0 ile 100 arasında bir tam sayı olmalıdır.') from exc
        if not 0 <= passing_score <= 100:
            raise ExamServiceError('Geçme barajı 0 ile 100 arasında olmalıdır.')
        exam.passing_score = passing_score
        update_fields.append('passing_score')

    if not update_fields:
        raise ExamServiceError('Güncellenecek en az bir geçerli alan (title, duration, passing_score) sağlanmalıdır.')

    exam.save(update_fields=update_fields)
    return exam


@transaction.atomic
def exam_delete(*, actor, exam_id):
    exam = LevelExam.objects.filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sınav bulunamadı.')
    if not instructor_can_access_object(obj=exam, user=actor):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sinavlari silebilirsiniz.'
        )

    has_student_activity = (
        exam.assignments.exists()
        or exam.sessions.exists()
        or exam.sonuclar.exists()
        or exam.writing_submissions.exists()
        or exam.student_answers.exists()
    )
    if has_student_activity:
        raise ExamServiceError(
            'Öğrenci ataması veya sınav kaydı bulunan sınavlar silinemez; bunun yerine taslağa çekebilirsiniz.'
        )

    exam.delete()
