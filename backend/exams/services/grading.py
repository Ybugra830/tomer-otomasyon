import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.selectors import (
    student_profile_by_identity_no,
    student_profile_get,
    student_user_with_profile_get,
)
from accounts.services import AccountNotFoundError, AccountServiceError, student_level_update
from analytics.services import experiment_event_log_create
from communications.services import create_personal_announcement

from ..level_rules import (
    get_student_level_status,
    is_score_passing,
    normalize_student_level,
    resolve_passing_score,
)
from ..models import (
    CEFR_LEVEL_CHOICES,
    LevelExam,
    Question,
    StudentAnswer,
    StudentExamAssignment,
    StudentExamResult,
    StudentLevelEvaluation,
)
from ..selectors import (
    MODULE_ORDER,
    REQUIRED_SCORE_FIELDS,
    SCORE_FIELDS,
    instructor_branch_get,
    instructor_student_evaluation_context_get,
    is_admin_user,
    normalize_exam_language,
)
from .exceptions import ExamNotFoundError, ExamPermissionError, ExamServiceError


logger = logging.getLogger(__name__)
VALID_CEFR_LEVELS = {value for value, _label in CEFR_LEVEL_CHOICES}


@transaction.atomic
def admin_or_instructor_assign_exam(*, actor, tc_pasaport_no, exam_id=None):
    """G4: Yönetici veya eğitmen tarafından kimlik numarasıyla öğrenciye sınav atar."""
    if not tc_pasaport_no:
        raise ExamServiceError('tc_pasaport_no parametresi zorunludur.')

    actor_is_admin = is_admin_user(actor)
    instructor_branch = None
    if not actor_is_admin:
        instructor_branch = instructor_branch_get(user=actor)
        if instructor_branch is None:
            raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    profile = student_profile_by_identity_no(identity_no=tc_pasaport_no)
    if profile is None:
        raise ExamNotFoundError(
            f'Bu kimlik numarasina ({tc_pasaport_no}) sahip ogrenci bulunamadi.'
        )
    student_user = profile.user
    if not student_user.is_active or profile.approval_status == 'REDDEDILDI':
        raise ExamServiceError('Onaylanmamış veya reddedilmiş öğrenciye sınav atanamaz.')

    if not actor_is_admin and normalize_exam_language(profile.language) != instructor_branch:
        raise ExamPermissionError(
            'Yalnızca kendi branşınızdaki öğrencilere sınav atayabilirsiniz.'
        )

    if exam_id:
        exam = LevelExam.objects.filter(id=exam_id).first()
        if exam is None:
            raise ExamNotFoundError('Belirtilen sinav bulunamadi.')
        if not actor_is_admin and normalize_exam_language(exam.language) != instructor_branch:
            raise ExamPermissionError(
                'Yalnızca kendi branşınızdaki sınavları atayabilirsiniz.'
            )
        if not exam.is_published:
            raise ExamServiceError('Taslak (yayında olmayan) bir sınav öğrenciye atanamaz.')
    else:
        exam_qs = LevelExam.objects.filter(exam_type='PLACEMENT', is_published=True)
        if not actor_is_admin:
            exam_qs = exam_qs.filter(language=instructor_branch)
        exam = exam_qs.order_by('-id').first()
        if exam is None:
            raise ExamNotFoundError(
                'Sistemde aktif bir Seviye Tespit Sinavi bulunamadi. Lutfen once bir sinav olusturun.'
            )

    if StudentExamAssignment.objects.filter(student=student_user, exam=exam).exists():
        raise ExamServiceError('Bu ogrenciye zaten bir seviye tespit sinavi atanmis!')

    assignment = StudentExamAssignment.objects.create(
        student=student_user,
        exam=exam,
        assigned_by=actor,
        status='BEKLIYOR',
    )

    experiment_event_log_create(
        action_type='EXAM_ASSIGN',
        task_code='G4',
        actor=actor,
        target_type='StudentExamAssignment',
        target_id=str(assignment.id),
        is_success=True,
        metadata={
            'student_id': student_user.id,
            'exam_id': exam.id,
            'exam_type': exam.exam_type,
        },
        apply_duration_cap=False,
    )

    return assignment


@transaction.atomic
def instructor_assign_exams(*, instructor, student_id, exam_ids):
    """G4: Eğitmenin kendi branşındaki öğrenciye toplu sınav atamasını atomik yürütür."""
    if not student_id or not isinstance(exam_ids, list) or not exam_ids:
        raise ExamServiceError('Öğrenci ID ve geçerli sınav ID dizisi sağlanmalıdır.')

    try:
        deduped_exam_ids = list(dict.fromkeys(int(exam_id) for exam_id in exam_ids))
    except (TypeError, ValueError) as exc:
        raise ExamServiceError('Sınav ID değerleri sayısal olmalıdır.') from exc

    instructor_lang = instructor_branch_get(user=instructor)
    if instructor_lang is None:
        raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    student = student_user_with_profile_get(student_id=student_id)
    if student is None:
        raise ExamNotFoundError('Öğrenci bulunamadı.')

    profile = student_profile_get(user=student, lock_row=True)
    if profile is None:
        raise ExamNotFoundError('Öğrenci profili bulunamadı.')
    if not student.is_active or profile.approval_status == 'REDDEDILDI':
        raise ExamServiceError('Onaylanmamış veya reddedilmiş öğrenciye sınav atanamaz.')

    if normalize_exam_language(profile.language) != instructor_lang:
        raise ExamPermissionError('Öğrenci dili eğitmen branşıyla eşleşmiyor.')

    exams = list(
        LevelExam.objects.filter(id__in=deduped_exam_ids, language=instructor_lang)
        .select_related('level')
    )
    if len(exams) != len(deduped_exam_ids):
        raise ExamPermissionError(
            'Seçilen sınavlardan bazıları branşınızla eşleşmiyor veya bulunamadı.'
        )
    if any(not exam.is_published for exam in exams):
        raise ExamServiceError('Yalnızca yayında olan sınavlar öğrenciye atanabilir.')

    level_status = get_student_level_status(profile)
    estimated_level = level_status['estimated_level']
    confirmed_level = level_status['confirmed_level']

    if confirmed_level:
        if any(exam.exam_type == 'PLACEMENT' for exam in exams):
            raise ExamServiceError(
                'Kesin seviyesi bulunan öğrenciye seviye tespit sınavı atanamaz.'
            )
        invalid_modules = [
            exam for exam in exams
            if exam.exam_type not in MODULE_ORDER
            or normalize_student_level(getattr(exam.level, 'ad', None)) != confirmed_level
        ]
        if invalid_modules:
            raise ExamServiceError(
                f'Yalnızca öğrencinin kesin {confirmed_level} seviyesindeki modül sınavları atanabilir.'
            )
    else:
        if any(exam.exam_type != 'PLACEMENT' for exam in exams):
            raise ExamServiceError(
                'Seviyesi kesinleşmemiş öğrenciye yalnızca seviye tespit sınavı atanabilir.'
            )
        if estimated_level and any(
            exam.level is not None
            and normalize_student_level(getattr(exam.level, 'ad', None)) != estimated_level
            for exam in exams
        ):
            raise ExamServiceError(
                f'Yalnızca öğrencinin tahmini {estimated_level} seviyesindeki seviye tespit sınavı atanabilir.'
            )

    assigned_ids = []
    for exam in exams:
        if exam.exam_type == 'PLACEMENT' and exam.questions.count() == 0:
            pool = Question.objects.filter(language=exam.language)
            if exam.level_id:
                pool = pool.filter(level_id=exam.level_id)
            questions = list(pool.order_by('?')[:exam.total_questions])
            if questions:
                exam.questions.add(*questions)

        existing = (
            StudentExamAssignment.objects.filter(student=student, exam=exam)
            .order_by('-assigned_at')
            .first()
        )
        if existing:
            if existing.status in ('BASARISIZ', 'TAMAMLANDI'):
                existing.status = 'BEKLIYOR'
                existing.achieved_score = None
                existing.assigned_by = instructor
                existing.assigned_at = timezone.now()
                existing.save(update_fields=[
                    'status',
                    'achieved_score',
                    'assigned_by',
                    'assigned_at',
                ])
                assigned_ids.append(existing.id)
        else:
            created_assignment = StudentExamAssignment.objects.create(
                student=student,
                exam=exam,
                assigned_by=instructor,
                status='BEKLIYOR',
            )
            assigned_ids.append(created_assignment.id)

    experiment_event_log_create(
        action_type='EXAM_ASSIGN',
        task_code='G4',
        actor=instructor,
        target_type='Student',
        target_id=str(student.id),
        is_success=True,
        metadata={
            'student_id': student.id,
            'exam_ids': deduped_exam_ids,
            'assigned_count': len(assigned_ids),
        },
        apply_duration_cap=False,
    )

    return len(assigned_ids)


@transaction.atomic
def instructor_level_up_student(*, instructor, student_id, new_level):
    """
    G6: Yazma puanı içeren kur değerlendirmesi bulunan öğrencinin kurunu
    accounts.services.student_level_update üzerinden yükseltir.
    """
    normalized_level = str(new_level or '').strip().upper()
    if not student_id or normalized_level not in VALID_CEFR_LEVELS:
        raise ExamServiceError('Geçerli bir student_id ve new_level (A1-C2) sağlanmalıdır.')

    instructor_branch = instructor_branch_get(user=instructor)
    if instructor_branch is None:
        raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    student = student_user_with_profile_get(student_id=student_id)
    if student is None:
        raise ExamNotFoundError('Öğrenci bulunamadı.')

    profile = student_profile_get(user=student)
    if profile is None:
        raise ExamServiceError('Öğrenci profili bulunamadı.')

    if normalize_exam_language(profile.language) != instructor_branch:
        raise ExamPermissionError(
            'Yalnızca kendi branşınızdaki öğrencilerin kurunu yükseltebilirsiniz.'
        )

    has_complete_evaluation = StudentLevelEvaluation.objects.filter(
        student=student,
        writing_score__isnull=False,
    ).exists()
    if not has_complete_evaluation:
        raise ExamServiceError(
            'Yazma puanı girilmiş bir kur değerlendirme kaydı olmadan seviye yükseltilemez.'
        )

    try:
        _updated_profile, previous_level = student_level_update(
            student=student,
            new_level=normalized_level,
        )
    except (AccountNotFoundError, AccountServiceError) as exc:
        raise ExamServiceError(str(exc)) from exc

    experiment_event_log_create(
        action_type='LEVEL_UP',
        task_code='G6',
        actor=instructor,
        target_type='Student',
        target_id=str(student.id),
        is_success=True,
        metadata={
            'student_id': student.id,
            'previous_level': previous_level,
            'new_level': normalized_level,
        },
        apply_duration_cap=False,
    )

    return normalized_level


@transaction.atomic
def instructor_save_level_evaluation(*, instructor, student_id, payload):
    """
    G6: Kur değerlendirme karnesini kaydeder ve öğrenci seviyesini
    accounts.services.student_level_update üzerinden atomik olarak günceller.
    """
    student, _profile, _branch = instructor_student_evaluation_context_get(
        instructor=instructor,
        student_id=student_id,
    )

    parsed_scores = {}
    for field in SCORE_FIELDS:
        raw_value = payload.get(field)
        if raw_value in (None, ''):
            if field in REQUIRED_SCORE_FIELDS:
                raise ExamServiceError(f'{field} alanı zorunludur.')
            parsed_scores[field] = None
            continue

        if isinstance(raw_value, bool):
            raise ExamServiceError(f'{field} 0 ile 100 arasında bir sayı olmalıdır.')
        try:
            score = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise ExamServiceError(f'{field} 0 ile 100 arasında bir sayı olmalıdır.') from exc
        if not 0 <= score <= 100:
            raise ExamServiceError(f'{field} 0 ile 100 arasında olmalıdır.')
        parsed_scores[field] = round(score, 2)

    is_passed = payload.get('is_passed')
    if not isinstance(is_passed, bool):
        raise ExamServiceError('is_passed alanı true veya false olmalıdır.')

    assigned_new_level = str(payload.get('assigned_new_level') or '').strip().upper()
    if assigned_new_level not in VALID_CEFR_LEVELS:
        raise ExamServiceError('assigned_new_level A1, A2, B1, B2, C1 veya C2 olmalıdır.')

    score_values = [score for score in parsed_scores.values() if score is not None]
    average_score = round(sum(score_values) / len(score_values), 2)
    instructor_notes = str(payload.get('instructor_notes') or '').strip()

    locked_profile = student_profile_get(user=student, lock_row=True)
    if locked_profile is None:
        raise ExamNotFoundError('Öğrenci profili bulunamadı.')

    evaluated_level = str(locked_profile.level or '').strip().upper()
    if evaluated_level not in VALID_CEFR_LEVELS:
        raise ExamServiceError('Öğrencinin mevcut kur bilgisi geçersiz.')

    evaluation = StudentLevelEvaluation.objects.create(
        student=student,
        instructor=instructor,
        evaluated_level=evaluated_level,
        average_score=average_score,
        is_passed=is_passed,
        assigned_new_level=assigned_new_level,
        instructor_notes=instructor_notes,
        **parsed_scores,
    )

    student_level_update(
        student=student,
        new_level=assigned_new_level,
        lock_row=False,
    )

    if instructor_notes:
        status_label = 'Geçti' if is_passed else 'Kaldı'
        create_personal_announcement(
            instructor=instructor,
            student_profile=locked_profile,
            title=f'Kur Değerlendirme Notu ({evaluated_level} - {status_label})',
            content=instructor_notes,
        )

    experiment_event_log_create(
        action_type='LEVEL_EVALUATION_SAVE',
        task_code='G6',
        actor=instructor,
        target_type='StudentLevelEvaluation',
        target_id=str(evaluation.id),
        is_success=True,
        metadata={
            'student_id': student.id,
            'evaluated_level': evaluation.evaluated_level,
            'assigned_new_level': evaluation.assigned_new_level,
            'average_score': evaluation.average_score,
            'is_passed': evaluation.is_passed,
        },
        apply_duration_cap=False,
    )

    return evaluation


@transaction.atomic
def instructor_grade_writing(
    *,
    instructor,
    answer_id,
    is_writing_successful=None,
    score=None,
    feedback='',
):
    """
    G5: Eğitmenin yazma becerisi cevabını değerlendirmesini atomik olarak işler,
    StudentAnswer, StudentExamAssignment ve StudentExamResult kayıtlarını günceller,
    gerektiğinde accounts.services.student_level_update üzerinden seviye günceller
    ve ExperimentEventLog kaydı yazar.
    """
    if answer_id is None or (is_writing_successful is None and score is None):
        raise ExamServiceError('answer_id ve is_writing_successful veya score alanları zorunludur.')

    instructor_branch = instructor_branch_get(user=instructor)
    if instructor_branch is None:
        raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    parsed_score = None
    if score is not None and score != '':
        if isinstance(score, bool):
            raise ExamServiceError('score 0 ile 100 arasında bir sayı olmalıdır.')
        try:
            parsed_score = round(float(score), 2)
        except (TypeError, ValueError) as exc:
            raise ExamServiceError('score 0 ile 100 arasında bir sayı olmalıdır.') from exc
        if not 0 <= parsed_score <= 100:
            raise ExamServiceError('score 0 ile 100 arasında olmalıdır.')

    student_answer = (
        StudentAnswer.objects.select_related('student', 'exam', 'exam__level')
        .filter(id=answer_id)
        .first()
    )
    if student_answer is None:
        raise ExamNotFoundError('Cevap kaydı bulunamadı.')

    student = student_answer.student
    exam = student_answer.exam
    student_profile = student_profile_get(user=student)
    student_lang = normalize_exam_language(student_profile.language) if student_profile else None
    exam_lang = normalize_exam_language(exam.language)

    if exam_lang != instructor_branch or student_lang != instructor_branch:
        raise ExamPermissionError(
            'Sadece kendi branşınızdaki sınav ve öğrencileri değerlendirebilirsiniz.'
        )

    passing_threshold = resolve_passing_score(exam)
    if is_writing_successful is None:
        resolved_success = parsed_score >= passing_threshold
    elif isinstance(is_writing_successful, str):
        resolved_success = is_writing_successful.lower() in ('true', '1', 'yes')
    else:
        resolved_success = bool(is_writing_successful)

    final_writing_score = parsed_score if parsed_score is not None else (100.0 if resolved_success else 0.0)
    cleaned_feedback = str(feedback or '').strip()

    student_answer.is_correct = resolved_success
    student_answer.score = final_writing_score
    student_answer.instructor_feedback = cleaned_feedback
    student_answer.save(update_fields=['is_correct', 'score', 'instructor_feedback'])

    exam_questions = list(exam.questions.all())
    exam_mc_total = sum(
        1
        for q in exam_questions
        if not (exam.exam_type == 'WRITING' or q.question_type == 'WRITING' or not q.correct_answer)
    )

    mc_answers = StudentAnswer.objects.filter(
        student=student,
        exam=exam,
    ).filter(Q(text_answer__isnull=True) | Q(text_answer=''))
    mc_total = mc_answers.count()
    mc_correct = mc_answers.filter(is_correct=True).count()

    writing_answers = list(
        StudentAnswer.objects.filter(
            student=student,
            exam=exam,
        ).exclude(Q(text_answer__isnull=True) | Q(text_answer=''))
    )
    pending_writing_count = sum(1 for w in writing_answers if w.score is None)

    if pending_writing_count > 0:
        experiment_event_log_create(
            action_type='WRITING_GRADE',
            task_code='G5',
            actor=instructor,
            target_type='StudentAnswer',
            target_id=str(student_answer.id),
            is_success=True,
            metadata={
                'student_id': student.id,
                'exam_id': exam.id,
                'is_writing_successful': resolved_success,
                'score': final_writing_score,
                'feedback': cleaned_feedback,
                'pending_writing_count': pending_writing_count,
            },
            apply_duration_cap=False,
        )
        return {
            'status': 'partial',
            'message': (
                f'Yazma cevabı puanlandı ({final_writing_score}). '
                f'Bu sınavda değerlendirilmeyi bekleyen {pending_writing_count} yazma cevabı daha var.'
            ),
            'score': final_writing_score,
            'is_writing_successful': resolved_success,
            'pending_writing_count': pending_writing_count,
            'feedback': cleaned_feedback,
        }

    writing_count = len(writing_answers) or 1
    writing_scores = [
        float(w.score) if w.score is not None else float(final_writing_score)
        for w in (writing_answers or [student_answer])
    ]
    writing_avg = sum(writing_scores) / writing_count

    if exam_mc_total == 0:
        success_rate = round(writing_avg, 2)
    else:
        weighted_writing = sum(s / 100.0 for s in writing_scores)
        success_rate = round(((mc_correct + weighted_writing) / (exam_mc_total + writing_count)) * 100, 2)

    total_questions = (exam_mc_total or mc_total) + writing_count
    total_correct = mc_correct + sum(1 for w in (writing_answers or [student_answer]) if w.is_correct)

    latest_assignment = (
        StudentExamAssignment.objects.filter(student=student, exam=exam)
        .order_by('-assigned_at', '-id')
        .first()
    )
    if latest_assignment is not None:
        latest_assignment.achieved_score = success_rate
        latest_assignment.status = 'TAMAMLANDI'
        if not latest_assignment.completed_at:
            latest_assignment.completed_at = timezone.now()
        latest_assignment.save(update_fields=['achieved_score', 'status', 'completed_at'])

    if exam.level:
        estimated_level = exam.level.ad
    elif student_profile and student_profile.level and student_profile.level != 'Belirlenmedi':
        estimated_level = student_profile.level
    else:
        estimated_level = 'A1'

    if not estimated_level:
        estimated_level = 'A1'

    downgrade_map = {
        'C2': 'C1',
        'C1': 'B2',
        'B2': 'B1',
        'B1': 'A2',
        'A2': 'A1',
        'A1': 'A1',
    }

    is_passed = is_score_passing(success_rate, exam)
    if is_passed:
        new_level = estimated_level.upper()
        decision = 'KALIR'
    else:
        new_level = downgrade_map.get(estimated_level.upper(), 'A1')
        decision = 'DÜŞER'

    exam_result = StudentExamResult.objects.filter(user=student, exam=exam).first()
    if exam_result:
        exam_result.score = success_rate
        exam_result.is_passed = is_passed
        exam_result.save(update_fields=['score', 'is_passed'])
    else:
        StudentExamResult.objects.create(
            user=student,
            exam=exam,
            score=success_rate,
            is_passed=is_passed,
        )

    if exam.exam_type == 'PLACEMENT':
        student_level_update(
            student=student,
            new_level=new_level,
            create_if_missing=True,
            confirm=True,
        )
    else:
        new_level = (
            student_profile.level.upper()
            if student_profile and student_profile.level and student_profile.level != 'Belirlenmedi'
            else new_level
        )

    experiment_event_log_create(
        action_type='WRITING_GRADE',
        task_code='G5',
        actor=instructor,
        target_type='StudentAnswer',
        target_id=str(student_answer.id),
        is_success=True,
        metadata={
            'student_id': student.id,
            'exam_id': exam.id,
            'is_writing_successful': resolved_success,
            'score': final_writing_score,
            'success_rate': success_rate,
            'assigned_level': new_level,
            'feedback': cleaned_feedback,
        },
        apply_duration_cap=False,
    )

    return {
        'status': 'success',
        'message': f'Değerlendirme tamamlandı. Puan: {final_writing_score} ({decision.lower()} → {new_level})',
        'score': final_writing_score,
        'is_writing_successful': resolved_success,
        'is_passed': is_passed,
        'mc_correct': mc_correct,
        'mc_total': exam_mc_total or mc_total,
        'total_correct': total_correct,
        'total_questions': total_questions,
        'success_rate': success_rate,
        'estimated_level': estimated_level,
        'decision': decision,
        'assigned_level': new_level,
        'feedback': cleaned_feedback,
    }
