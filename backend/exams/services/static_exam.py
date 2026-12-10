import logging

from django.db import transaction
from django.utils import timezone

from accounts.selectors import student_profile_get
from accounts.services import AccountNotFoundError, AccountServiceError, student_level_update
from analytics.services import experiment_event_log_create

from ..level_rules import is_score_passing, normalize_student_level
from ..models import LevelExam, StudentAnswer, StudentExamAssignment, StudentExamResult
from ..selectors import MODULE_ORDER
from .exceptions import ExamNotFoundError, ExamPermissionError, ExamServiceError


# Mevcut testlerin `assertLogs('exams.views', level='INFO')` beklentisiyle uyumludur.
logger = logging.getLogger('exams.views')


def _is_writing_question(exam, question):
    module = exam.exam_type if exam.exam_type in MODULE_ORDER else question.question_type
    return module == 'WRITING' or not question.correct_answer


def _parse_static_exam_answers(raw_answers):
    normalized_answers = {}
    if isinstance(raw_answers, list):
        for answer in raw_answers:
            if not isinstance(answer, dict) or answer.get('question_id') is None:
                raise ExamServiceError('Her cevap question_id içeren bir nesne olmalıdır.')
            if answer.get('text_answer') not in (None, ''):
                value = answer['text_answer']
            else:
                value = ''
                for key in ('selected_option', 'answer', 'value'):
                    if key in answer:
                        value = answer[key]
                        break
            normalized_answers[answer['question_id']] = value
    elif isinstance(raw_answers, dict):
        normalized_answers = dict(raw_answers)
    else:
        raise ExamServiceError('answers alanı bir liste veya nesne olmalıdır.')

    parsed_answers = {}
    try:
        for question_id, value in normalized_answers.items():
            parsed_question_id = int(question_id)
            if parsed_question_id <= 0:
                raise ValueError
            parsed_answers[parsed_question_id] = value
    except (TypeError, ValueError) as exc:
        raise ExamServiceError('Tüm question_id değerleri pozitif tam sayı olmalıdır.') from exc

    return parsed_answers


@transaction.atomic
def static_exam_submit(*, student, exam_id, raw_answers, assignment_id=None):
    """
    G2: Öğrencinin atanmış statik sınav cevaplarını atomik olarak kaydeder,
    atanmamış ve mükerrer gönderimleri engeller ve ExperimentEventLog kaydı düşer.
    """
    exam = LevelExam.objects.select_related('level').filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sinav bulunamadi.')

    if not exam.is_published:
        raise ExamPermissionError('Bu sınav yayında olmadığı için gönderim yapılamaz.')

    normalized_answers = _parse_static_exam_answers(raw_answers)

    all_exam_questions = list(exam.questions.select_related('level').order_by('id'))
    total_exam_mc = sum(
        1 for q in all_exam_questions if not _is_writing_question(exam, q)
    )

    question_ids = list(normalized_answers)
    questions_by_id = {q.id: q for q in all_exam_questions if q.id in question_ids}
    missing_question_ids = sorted(set(question_ids) - set(questions_by_id))
    if missing_question_ids:
        raise ExamServiceError(
            'Bazı sorular bu sınava ait değil veya bulunamadı.',
            extra={'question_ids': missing_question_ids},
        )

    grouped_answers = {module: [] for module in MODULE_ORDER}
    for question_id, value in normalized_answers.items():
        question = questions_by_id[question_id]
        module = exam.exam_type if exam.exam_type in MODULE_ORDER else question.question_type
        if module not in grouped_answers:
            raise ExamServiceError(f'Desteklenmeyen soru modülü: {module}')
        grouped_answers[module].append((question, value))

    assignment_queryset = StudentExamAssignment.objects.select_for_update().filter(
        student=student,
        exam=exam,
        status__in=['BEKLIYOR', 'BASLATILDI'],
    )
    if assignment_id is not None:
        assignment_queryset = assignment_queryset.filter(id=assignment_id)

    assignment = assignment_queryset.order_by('-assigned_at', '-id').first()
    if assignment is None:
        completed_qs = StudentExamAssignment.objects.filter(
            student=student,
            exam=exam,
            status='TAMAMLANDI',
        )
        if assignment_id is not None:
            completed_qs = completed_qs.filter(id=assignment_id)
        if completed_qs.exists():
            raise ExamServiceError(
                'Bu sınav daha önce tamamlanmış, mükerrer gönderim yapılamaz.'
            )
        raise ExamNotFoundError('Aktif sinav atamasi bulunamadi.')

    logger.info(
        '[SUBMIT_EXAM] student=%s exam=%s modules=%s total=%s',
        student.username,
        exam.id,
        {module: len(items) for module, items in grouped_answers.items()},
        len(normalized_answers),
    )

    total_multiple_choice = 0
    correct_multiple_choice = 0
    has_writing_answer = False
    saved_count = 0

    for module in MODULE_ORDER:
        for question, value in grouped_answers[module]:
            is_writing_question = module == 'WRITING' or not question.correct_answer
            selected_option = None
            text_answer = None
            is_correct = False

            if is_writing_question:
                has_writing_answer = True
                text_answer = str(value) if value not in (None, '') else None
            else:
                selected_option = str(value).strip().upper() if value not in (None, '') else None
                total_multiple_choice += 1
                is_correct = bool(
                    question.correct_answer
                    and selected_option
                    and question.correct_answer.strip().upper() == selected_option
                )
                if is_correct:
                    correct_multiple_choice += 1

            answer, created = StudentAnswer.objects.update_or_create(
                student=student,
                exam=exam,
                question=question,
                defaults={
                    'selected_option': selected_option,
                    'text_answer': text_answer,
                    'is_correct': is_correct,
                    'score': None,
                },
            )
            saved_count += 1
            logger.info(
                '[SUBMIT_EXAM][%s] student=%s exam=%s question=%s answer=%s action=%s',
                module,
                student.username,
                exam.id,
                question.id,
                answer.id,
                'created' if created else 'updated',
            )

    if total_exam_mc > 0:
        score = round((correct_multiple_choice / total_exam_mc) * 100, 2)
    else:
        score = None

    assignment.status = 'TAMAMLANDI'
    assignment.achieved_score = score
    assignment.completed_at = timezone.now()
    assignment.save(update_fields=['status', 'achieved_score', 'completed_at'])

    assigned_level = None
    if exam.exam_type == 'PLACEMENT' and not has_writing_answer and score is not None:
        is_passed = is_score_passing(score, exam)
        profile = student_profile_get(user=student)
        base_level = (
            normalize_student_level(getattr(exam.level, 'ad', None))
            or normalize_student_level(getattr(profile, 'level', None))
            or 'A1'
        )
        downgrade_map = {
            'C2': 'C1',
            'C1': 'B2',
            'B2': 'B1',
            'B1': 'A2',
            'A2': 'A1',
            'A1': 'A1',
        }
        assigned_level = base_level if is_passed else downgrade_map.get(base_level, 'A1')

        exam_result = StudentExamResult.objects.filter(user=student, exam=exam).first()
        if exam_result:
            exam_result.score = score
            exam_result.is_passed = is_passed
            exam_result.save(update_fields=['score', 'is_passed'])
        else:
            StudentExamResult.objects.create(
                user=student,
                exam=exam,
                score=score,
                is_passed=is_passed,
            )

        try:
            student_level_update(
                student=student,
                new_level=assigned_level,
                create_if_missing=True,
                confirm=True,
            )
        except (AccountNotFoundError, AccountServiceError):
            pass

    experiment_event_log_create(
        action_type='EXAM_SUBMIT',
        task_code='G2',
        actor=student,
        target_type='StudentExamAssignment',
        target_id=str(assignment.id),
        is_success=True,
        metadata={
            'exam_id': exam.id,
            'exam_type': exam.exam_type,
            'score': score,
            'total_saved': saved_count,
            'total_mc_questions': total_exam_mc,
        },
        apply_duration_cap=False,
    )

    logger.info(
        '[SUBMIT_EXAM] completed student=%s exam=%s saved=%s received=%s score=%s',
        student.username,
        exam.id,
        saved_count,
        len(normalized_answers),
        score,
    )

    return {
        'status': 'success',
        'message': 'Sınav cevaplarınız başarıyla veritabanına kaydedildi.',
        'score': score,
        'correct_count': correct_multiple_choice,
        'total_mc_questions': total_exam_mc,
        'total_saved': saved_count,
        'total_received': len(normalized_answers),
    }
