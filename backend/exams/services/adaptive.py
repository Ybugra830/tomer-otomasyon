from django.db import transaction

from accounts.selectors import student_profile_get
from accounts.services import AccountNotFoundError, student_level_update
from analytics.services import experiment_event_log_create
from api.models import Seviye

from ..models import (
    LevelExam,
    Question,
    StudentAdaptiveAnswer,
    StudentExamAssignment,
    StudentExamSession,
)
from ..selectors import normalize_exam_language
from .exceptions import ExamNotFoundError, ExamServiceError


LEVEL_ORDER = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
MAX_QUESTIONS = 20
STREAK_THRESHOLD = 2


def _get_level_index(seviye_obj):
    ad = seviye_obj.ad.upper().strip()
    if ad in LEVEL_ORDER:
        return LEVEL_ORDER.index(ad)
    return 0


def _get_seviye_by_index(index):
    clamped = max(0, min(index, len(LEVEL_ORDER) - 1))
    return Seviye.objects.filter(ad__iexact=LEVEL_ORDER[clamped]).first()


def _eligible_adaptive_questions_queryset(language=None):
    """Adaptif sınavda yalnızca 4 şıklı, geçerli doğru cevabı olan ve dile uygun soruları seçer."""
    qs = (
        Question.objects.exclude(question_type='WRITING')
        .filter(correct_answer__in=['A', 'B', 'C', 'D'])
        .exclude(option_a__isnull=True)
        .exclude(option_a__exact='')
        .exclude(option_b__isnull=True)
        .exclude(option_b__exact='')
        .exclude(option_c__isnull=True)
        .exclude(option_c__exact='')
        .exclude(option_d__isnull=True)
        .exclude(option_d__exact='')
    )
    if language:
        qs = qs.filter(language=language)
    return qs


def _pick_next_question(session, language=None):
    answered_ids = session.answers.values_list('question_id', flat=True)
    current_level = session.current_level
    effective_lang = language or normalize_exam_language(getattr(session.exam, 'language', None))
    base_qs = _eligible_adaptive_questions_queryset(language=effective_lang).exclude(id__in=answered_ids)

    question = (
        base_qs.filter(level=current_level)
        .order_by('?')
        .first()
    )
    if question:
        return question

    idx = _get_level_index(current_level)
    for offset in [1, -1, 2, -2, 3, -3, 4, -4, 5, -5]:
        neighbor = idx + offset
        if 0 <= neighbor < len(LEVEL_ORDER):
            neighbor_level = _get_seviye_by_index(neighbor)
            if neighbor_level is None:
                continue
            question = (
                base_qs.filter(level=neighbor_level)
                .order_by('?')
                .first()
            )
            if question:
                return question

    return base_qs.order_by('?').first()


def _compute_streak(session, is_correct_value):
    recent_answers = (
        session.answers.order_by('-id')
        .values_list('is_correct', flat=True)[:STREAK_THRESHOLD]
    )
    streak = 0
    for ans in recent_answers:
        if ans == is_correct_value:
            streak += 1
        else:
            break
    return streak


@transaction.atomic
def adaptive_exam_start(*, student):
    profile = student_profile_get(user=student, lock_row=True)
    if profile is None:
        raise ExamNotFoundError('Ogrenci profili bulunamadi.')

    starting_level = Seviye.objects.filter(ad__iexact=profile.level).first() or Seviye.objects.first()
    student_lang = normalize_exam_language(profile.language)

    placement_qs = LevelExam.objects.filter(exam_type='PLACEMENT')
    if student_lang:
        placement_qs = placement_qs.filter(language=student_lang)

    exam = placement_qs.filter(is_published=True).order_by('-id').first()
    if not exam:
        if placement_qs.exists():
            raise ExamNotFoundError('Yayında olan bir Seviye Tespit Sınavı bulunamadı.')
        exam = LevelExam.objects.create(
            title='Adaptive Seviye Tespit Sinavi',
            language=student_lang or 'turkce',
            duration=60,
            total_questions=MAX_QUESTIONS,
            is_published=True,
        )

    existing_session = StudentExamSession.objects.filter(
        student=student,
        exam=exam,
        is_completed=False,
    ).select_related('current_level', 'exam').first()

    if existing_session:
        next_q = _pick_next_question(existing_session)
        if not next_q:
            raise ExamNotFoundError('Soru havuzunda uygun soru bulunamadi.')
        return {
            'created': False,
            'session': existing_session,
            'exam': exam,
            'question': next_q,
        }

    session = StudentExamSession.objects.create(
        student=student,
        exam=exam,
        current_level=starting_level,
    )
    StudentExamAssignment.objects.filter(
        student=student,
        exam=exam,
        status='BEKLIYOR',
    ).update(status='BASLATILDI')

    first_question = _pick_next_question(session)
    if not first_question:
        session.delete()
        raise ExamNotFoundError('Soru havuzunda uygun soru bulunamadi.')

    return {
        'created': True,
        'session': session,
        'exam': exam,
        'question': first_question,
    }


@transaction.atomic
def adaptive_answer_submit(*, student, session_id, question_id, selected_option):
    normalized_option = str(selected_option or '').upper().strip()
    if not all([session_id, question_id, normalized_option]):
        raise ExamServiceError('session_id, question_id ve selected_option zorunludur.')
    if normalized_option not in ('A', 'B', 'C', 'D'):
        raise ExamServiceError('Gecersiz sik. A, B, C veya D olmalidir.')

    session = (
        StudentExamSession.objects.select_for_update(of=('self',))
        .select_related('exam', 'current_level')
        .filter(id=session_id, student=student, is_completed=False)
        .first()
    )
    if session is None:
        raise ExamNotFoundError('Aktif sınav oturumu bulunamadı.')

    question = Question.objects.filter(id=question_id).first()
    if question is None:
        raise ExamNotFoundError('Soru bulunamadı.')

    if session.answers.filter(question=question).exists():
        raise ExamServiceError('Bu soruya zaten cevap verilmis.')

    is_correct = normalized_option == question.correct_answer
    StudentAdaptiveAnswer.objects.create(
        session=session,
        question=question,
        selected_option=normalized_option,
        is_correct=is_correct,
    )

    session.question_counter += 1
    if is_correct:
        session.correct_counter += 1

    current_idx = _get_level_index(session.current_level)
    if is_correct:
        if _compute_streak(session, True) >= STREAK_THRESHOLD and current_idx < len(LEVEL_ORDER) - 1:
            next_level = _get_seviye_by_index(current_idx + 1)
            if next_level is not None:
                session.current_level = next_level
    else:
        if _compute_streak(session, False) >= STREAK_THRESHOLD and current_idx > 0:
            prev_level = _get_seviye_by_index(current_idx - 1)
            if prev_level is not None:
                session.current_level = prev_level

    session.save()

    def _finish_session(note=None):
        session.is_completed = True
        session.save(update_fields=['is_completed'])
        StudentExamAssignment.objects.filter(
            student=student,
            exam=session.exam,
        ).exclude(status='TAMAMLANDI').update(status='TAMAMLANDI')

        experiment_event_log_create(
            action_type='ADAPTIVE_EXAM_COMPLETE',
            task_code='G2',
            actor=student,
            target_type='StudentExamSession',
            target_id=str(session.id),
            is_success=True,
            metadata={
                'exam_id': session.exam_id,
                'final_level': session.current_level.ad if session.current_level else None,
                'correct_count': session.correct_counter,
                'total_questions': session.question_counter,
            },
            apply_duration_cap=False,
        )
        result = {
            'status': 'completed',
            'is_finished': True,
            'redirect': f'/result/{session.id}',
            'correct_count': session.correct_counter,
            'total_questions': session.question_counter,
            'final_level': session.current_level.ad,
        }
        if note:
            result['note'] = note
        return result

    if session.question_counter >= MAX_QUESTIONS:
        return _finish_session()

    next_q = _pick_next_question(session)
    if not next_q:
        return _finish_session(note='Soru havuzu tukendi, sinav erken sonlandirildi.')

    return {
        'status': 'continue',
        'is_correct': is_correct,
        'current_level': session.current_level.ad,
        'question_counter': session.question_counter,
        'correct_counter': session.correct_counter,
        'next_question': next_q,
    }


@transaction.atomic
def adaptive_exam_result_get(*, student, session_id):
    session = (
        StudentExamSession.objects.select_related('exam', 'current_level')
        .filter(id=session_id, student=student, is_completed=True)
        .first()
    )
    if session is None:
        raise ExamNotFoundError('Tamamlanmış sınav oturumu bulunamadı.')

    total = session.question_counter
    correct = session.correct_counter
    wrong = total - correct
    score_percent = round((correct / total) * 100, 1) if total > 0 else 0
    final_level = session.current_level

    if final_level is not None:
        try:
            student_level_update(student=student, new_level=final_level.ad)
        except AccountNotFoundError:
            pass

    answers_data = []
    for ans in session.answers.select_related('question', 'question__level').order_by('id'):
        answers_data.append({
            'question_id': ans.question.id,
            'question_text': ans.question.text,
            'question_level': ans.question.level.ad,
            'is_reading': ans.question.is_reading,
            'selected_option': ans.selected_option,
            'correct_answer': ans.question.correct_answer,
            'is_correct': ans.is_correct,
        })

    return {
        'session_id': session.id,
        'exam_title': session.exam.title,
        'student': f'{student.first_name} {student.last_name}'.strip() or student.username,
        'total_questions': total,
        'correct_answers': correct,
        'wrong_answers': wrong,
        'score_percent': score_percent,
        'final_level': final_level.ad if final_level else None,
        'started_at': session.started_at.isoformat(),
        'answers': answers_data,
    }
