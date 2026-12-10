import unicodedata

from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone

from accounts.language_utils import canonicalize_language

from .level_rules import DEFAULT_PASSING_SCORE, is_score_passing, resolve_passing_score
from .models import (
    LevelExam,
    Question,
    StudentAnswer,
    StudentExamAssignment,
    StudentExamResult,
    StudentExamSession,
    StudentLevelEvaluation,
    StudentWritingSubmission,
)
from .exceptions import ExamNotFoundError, ExamPermissionError


MODULE_ORDER = ('GRAMMAR', 'READING', 'LISTENING', 'WRITING')
SCORE_FIELDS = (
    'grammar_score',
    'reading_score',
    'listening_score',
    'writing_score',
    'speaking_score',
)
REQUIRED_SCORE_FIELDS = SCORE_FIELDS[:4]
MODULE_FIELD_MAP = {
    'GRAMMAR': 'grammar_score',
    'READING': 'reading_score',
    'LISTENING': 'listening_score',
    'WRITING': 'writing_score',
}


def is_admin_user(user):
    return bool(
        user
        and getattr(user, 'is_authenticated', False)
        and (
            user.is_staff
            or user.is_superuser
            or getattr(user, 'user_type', None) == 'ADMIN'
        )
    )


def normalize_exam_language(value):
    """Tüm modüllerle aynı katalogdan kanonik sınav dil anahtarını üretir."""
    canonical = canonicalize_language(value)
    supported_languages = {
        key for key, _display_name in LevelExam._meta.get_field('language').choices
    }
    return canonical if canonical in supported_languages else None


def instructor_branch_get(*, user):
    """Eğitmenin branşını yalnızca profil departmanından güvenli biçimde çöz."""
    if not user or getattr(user, 'user_type', None) != 'INSTRUCTOR':
        return None
    try:
        department = user.instructor_profile.department
    except (AttributeError, ObjectDoesNotExist):
        return None
    return normalize_exam_language(department)


def instructor_can_access_object(*, obj, user):
    """ADMIN için her zaman True, INSTRUCTOR için yalnızca kendi dil branşına True döner."""
    if is_admin_user(user):
        return True
    if getattr(user, 'user_type', None) != 'INSTRUCTOR':
        return False
    inst_lang = instructor_branch_get(user=user)
    if inst_lang is None:
        return False
    if hasattr(obj, 'language') and obj.language != inst_lang:
        return False
    return True


def normalize_exam_type(exam):
    valid_types = {'PLACEMENT', 'GRAMMAR', 'LISTENING', 'READING', 'WRITING'}
    raw_type = str(getattr(exam, 'exam_type', '') or '').strip()
    raw_upper = raw_type.upper()
    if raw_upper in valid_types:
        return raw_upper

    display_type = ''
    if hasattr(exam, 'get_exam_type_display'):
        try:
            display_type = exam.get_exam_type_display()
        except Exception:
            display_type = ''

    search_text = ' '.join([
        raw_type,
        str(display_type or ''),
        str(getattr(exam, 'title', '') or ''),
    ])
    search_text = unicodedata.normalize('NFKD', search_text.lower())
    search_text = ''.join(ch for ch in search_text if not unicodedata.combining(ch))
    search_text = search_text.replace('ı', 'i')

    if 'placement' in search_text or 'seviye' in search_text or 'yetenek' in search_text:
        return 'PLACEMENT'
    if 'grammar' in search_text or 'gramer' in search_text:
        return 'GRAMMAR'
    if 'listening' in search_text or 'dinleme' in search_text:
        return 'LISTENING'
    if 'reading' in search_text or 'okuma' in search_text:
        return 'READING'
    if 'writing' in search_text or 'yazma' in search_text:
        return 'WRITING'
    return 'PLACEMENT'


def exam_sessions_completed_today_count():
    """Bugün (Europe/Istanbul yerel günü) tamamlanan statik sınav atamalarının sayısını döndürür."""
    today = timezone.localdate()
    return StudentExamAssignment.objects.filter(
        status='TAMAMLANDI',
        completed_at__date=today,
    ).count()


def student_has_exam_result(*, user):
    """Öğrencinin kesinleşmiş sınav sonucu olup olmadığını salt-okunur kontrol eder."""
    return StudentExamResult.objects.filter(user=user).exists()


def student_pending_assignments_queryset(*, student):
    return (
        StudentExamAssignment.objects.filter(student=student)
        .select_related('exam')
        .order_by('-assigned_at')
    )


def student_available_assignments_queryset(*, student):
    qs = (
        StudentExamAssignment.objects.filter(
            student=student,
            status__in=['BEKLIYOR', 'BASLATILDI'],
            exam__is_published=True,
        )
        .select_related('exam')
        .order_by('-assigned_at')
    )
    try:
        student_lang = normalize_exam_language(student.student_profile.language)
    except (AttributeError, ObjectDoesNotExist):
        student_lang = None
    if student_lang:
        qs = qs.filter(exam__language=student_lang)
    return qs


def student_own_evaluations_data_get(*, student):
    """Öğrencinin kur değerlendirmelerini ve puanlanmış sınav atamalarını tek listede döndürür."""
    results = []

    evaluations = StudentLevelEvaluation.objects.filter(student=student).only(
        'id',
        'evaluated_level',
        'average_score',
        'is_passed',
        'created_at',
    )
    for evaluation in evaluations:
        results.append({
            'id': f'evaluation-{evaluation.id}',
            'source': 'evaluation',
            'exam_name': f'{evaluation.evaluated_level} Kur Değerlendirmesi',
            'date': evaluation.created_at.isoformat(),
            'score': round(float(evaluation.average_score), 2),
            'status': 'SUCCESS' if evaluation.is_passed else 'RETRY_REQUIRED',
            '_sort_date': evaluation.created_at,
        })

    assignments = (
        StudentExamAssignment.objects.filter(
            student=student,
            status__in=('TAMAMLANDI', 'BASARISIZ'),
            achieved_score__isnull=False,
        )
        .select_related('exam')
        .only(
            'id',
            'status',
            'achieved_score',
            'assigned_at',
            'exam_id',
            'exam__title',
            'exam__exam_type',
            'exam__passing_score',
        )
    )
    for assignment in assignments:
        score = round(float(assignment.achieved_score), 2)
        is_successful = (
            assignment.status == 'TAMAMLANDI'
            and is_score_passing(score, assignment.exam)
        )
        results.append({
            'id': f'assignment-{assignment.id}',
            'assignment_id': assignment.id,
            'exam_id': assignment.exam_id,
            'exam_type': assignment.exam.exam_type,
            'assignment_status': assignment.status,
            'can_review': assignment.status == 'TAMAMLANDI',
            'source': 'assignment',
            'exam_name': assignment.exam.title,
            'date': assignment.assigned_at.isoformat(),
            'score': score,
            'status': 'SUCCESS' if is_successful else 'RETRY_REQUIRED',
            '_sort_date': assignment.assigned_at,
        })

    results.sort(key=lambda item: item['_sort_date'], reverse=True)
    for item in results:
        item.pop('_sort_date', None)
    return results


def static_exam_questions_for_user_get(*, exam_id, user):
    """Statik sınav ve sorularını rol/yayın/atama yetki denetimiyle döndürür."""
    exam = LevelExam.objects.filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sınav bulunamadı.')

    user_type = getattr(user, 'user_type', None)
    if is_admin_user(user):
        pass
    elif user_type == 'INSTRUCTOR':
        instructor_branch = instructor_branch_get(user=user)
        if instructor_branch is None or normalize_exam_language(exam.language) != instructor_branch:
            raise ExamPermissionError('Sadece kendi branşınızdaki sınavları görüntüleyebilirsiniz.')
    elif user_type == 'STUDENT':
        if not exam.is_published:
            raise ExamPermissionError('Bu sınav henüz yayında değil.')
        has_active_assignment = StudentExamAssignment.objects.filter(
            student=user,
            exam=exam,
            status__in=['BEKLIYOR', 'BASLATILDI'],
        ).exists()
        if not has_active_assignment:
            raise ExamPermissionError('Bu sınav için aktif atamanız bulunmamaktadır.')
    else:
        raise ExamPermissionError('Bu işlem için yetkiniz yok.')

    questions = exam.questions.select_related('level').order_by('id')
    return exam, questions


def student_active_assignment_for_exam_get(*, student, exam_id):
    """Öğrencinin verilen sınav için en güncel aktif atamasını salt-okunur döndürür."""
    if getattr(student, 'user_type', None) != 'STUDENT':
        return None
    return (
        StudentExamAssignment.objects.filter(
            student=student,
            exam_id=exam_id,
            status__in=['BEKLIYOR', 'BASLATILDI'],
        )
        .order_by('-assigned_at', '-id')
        .first()
    )


def student_completed_assignment_review_get(*, student, assignment_id):
    """
    Yalnızca öğrencinin kendi TAMAMLANDI durumundaki sınav ataması için soru bazlı
    analiz verisini döndürür. BEKLIYOR/BASLATILDI/BASARISIZ sınavlarda veya başka
    öğrencinin atamasında (IDOR) 403 fırlatarak doğru cevapları asla sızdırmaz.
    """
    assignment = (
        StudentExamAssignment.objects.select_related('exam', 'exam__level')
        .filter(id=assignment_id)
        .first()
    )
    if assignment is None:
        raise ExamNotFoundError('Sınav ataması bulunamadı.')

    if assignment.student_id != student.id:
        raise ExamPermissionError('Başka bir öğrencinin sınav analizine erişemezsiniz.')

    if assignment.status != 'TAMAMLANDI':
        raise ExamPermissionError(
            'Yalnızca tamamlanmış sınavların detaylı soru analizi görüntülenebilir.'
        )

    questions = list(assignment.exam.questions.select_related('level').order_by('id'))
    answers_by_qid = {
        ans.question_id: ans
        for ans in StudentAnswer.objects.filter(
            student=student,
            exam=assignment.exam,
        ).order_by('submitted_at', 'id')
    }
    writing_subs_by_qid = {
        sub.question_id: sub
        for sub in StudentWritingSubmission.objects.filter(
            student=student,
            exam=assignment.exam,
        ).order_by('submitted_at', 'id')
    }
    return assignment, questions, answers_by_qid, writing_subs_by_qid


def question_audio_for_user_get(*, user, question_id):
    """Dinleme sorusu ses dosyasına rol, branş ve aktif sınav ataması denetimi uygular."""
    question = Question.objects.filter(id=question_id).first()
    if question is None or not question.audio_file or not question.audio_file.name:
        raise ExamNotFoundError('Ses dosyası bulunamadı.')

    if is_admin_user(user):
        return question

    user_type = getattr(user, 'user_type', None)
    if user_type == 'INSTRUCTOR':
        if not instructor_can_access_object(obj=question, user=user):
            raise ExamPermissionError('Bu ses dosyasına erişim yetkiniz yok.')
        return question

    if user_type == 'STUDENT':
        has_access = StudentExamAssignment.objects.filter(
            student=user,
            status__in=['BEKLIYOR', 'BASLATILDI'],
            exam__is_published=True,
            exam__questions=question,
        ).exists()
        if not has_access:
            raise ExamPermissionError('Bu ses dosyasına erişim yetkiniz yok.')
        return question

    raise ExamPermissionError('Bu ses dosyasına erişim yetkiniz yok.')


def instructor_pending_writing_answers_queryset(*, instructor):
    instructor_branch = instructor_branch_get(user=instructor)
    if instructor_branch is None:
        raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    queryset = (
        StudentAnswer.objects.filter(
            score__isnull=True,
            text_answer__isnull=False,
            exam__language__iexact=instructor_branch,
        )
        .exclude(text_answer='')
        .select_related('student', 'exam', 'question')
        .order_by('submitted_at', 'id')
    )
    return instructor_branch, queryset


def instructor_student_evaluation_context_get(*, instructor, student_id):
    from accounts.selectors import student_profile_get, student_user_with_profile_get

    instructor_branch = instructor_branch_get(user=instructor)
    if instructor_branch is None:
        raise ExamPermissionError('Eğitmen branşı bulunamadı.')

    student = student_user_with_profile_get(student_id=student_id)
    if student is None:
        raise ExamNotFoundError('Öğrenci bulunamadı.')

    profile = student_profile_get(user=student)
    if profile is None:
        raise ExamNotFoundError('Öğrenci profili bulunamadı.')

    if normalize_exam_language(profile.language) != instructor_branch:
        raise ExamPermissionError('Bu öğrenci eğitmenin branşıyla eşleşmiyor.')

    return student, profile, instructor_branch


def _fallback_module_score(*, student, exam, module, reset_at=None):
    answers = StudentAnswer.objects.filter(student=student, exam=exam)
    if reset_at is not None:
        answers = answers.filter(submitted_at__gt=reset_at)
    graded_scores = list(
        answers.filter(score__isnull=False).values_list('score', flat=True)
    )
    if graded_scores:
        return round(sum(graded_scores) / len(graded_scores), 2), 'student_answer_score'

    if module == 'WRITING':
        return None, None

    multiple_choice_answers = answers.filter(
        question__correct_answer__isnull=False,
    ).exclude(question__correct_answer='')
    total = multiple_choice_answers.count()
    if total == 0:
        return None, None

    correct = multiple_choice_answers.filter(is_correct=True).count()
    return round((correct / total) * 100, 2), 'student_answer_accuracy'


def instructor_student_evaluation_summary_get(*, instructor, student_id):
    """Eğitmen için öğrencinin aktif dönem modül puanlarını ve ortalamasını derler."""
    student, profile, instructor_branch = instructor_student_evaluation_context_get(
        instructor=instructor,
        student_id=student_id,
    )

    current_level = str(profile.level or '').strip().upper()
    scores = {field: None for field in SCORE_FIELDS}
    sources = {}

    last_evaluation = (
        StudentLevelEvaluation.objects.filter(student=student)
        .order_by('-created_at', '-id')
        .first()
    )
    reset_at = last_evaluation.created_at if last_evaluation else None

    completed_qs = (
        StudentExamAssignment.objects.filter(
            student=student,
            status='TAMAMLANDI',
            exam__language__iexact=instructor_branch,
            exam__exam_type__in=MODULE_FIELD_MAP.keys(),
        )
        .select_related('exam', 'exam__level')
        .order_by('-assigned_at', '-id')
    )
    if reset_at is not None:
        completed_qs = completed_qs.filter(assigned_at__gt=reset_at)

    latest_by_module = {}
    for assignment in completed_qs:
        module = assignment.exam.exam_type
        if module not in latest_by_module:
            latest_by_module[module] = assignment

    for module, score_field in MODULE_FIELD_MAP.items():
        assignment = latest_by_module.get(module)
        if assignment is None:
            continue

        score = assignment.achieved_score
        score_source = 'achieved_score' if score is not None else None
        if score is None:
            score, score_source = _fallback_module_score(
                student=student,
                exam=assignment.exam,
                module=module,
                reset_at=reset_at,
            )

        scores[score_field] = round(float(score), 2) if score is not None else None
        sources[module.lower()] = {
            'assignment_id': assignment.id,
            'exam_id': assignment.exam.id,
            'exam_title': assignment.exam.title,
            'source': score_source,
            'passing_score': resolve_passing_score(assignment.exam),
            'is_passed': is_score_passing(score, assignment.exam) if score is not None else None,
        }

    available_scores = [score for score in scores.values() if score is not None]
    average_score = (
        round(sum(available_scores) / len(available_scores), 2)
        if available_scores else None
    )

    full_name = f'{student.first_name} {student.last_name}'.strip() or student.username
    return {
        'student': {
            'id': student.id,
            'full_name': full_name,
            'current_level': current_level or None,
            'language': normalize_exam_language(profile.language),
        },
        'evaluated_level': current_level or None,
        'passing_threshold': float(DEFAULT_PASSING_SCORE),
        'scores': scores,
        'average_score': average_score,
        'sources': sources,
    }


def admin_question_pool_queryset(
    *,
    user,
    level=None,
    is_reading=None,
    question_type=None,
    language=None,
    search=None,
):
    user.refresh_from_db()
    if is_admin_user(user):
        queryset = Question.objects.all()
        if language:
            canonical_lang = normalize_exam_language(language)
            if canonical_lang:
                queryset = queryset.filter(language=canonical_lang)
    elif getattr(user, 'user_type', None) == 'INSTRUCTOR':
        instructor_branch = instructor_branch_get(user=user)
        if instructor_branch is None:
            raise ExamPermissionError('Eğitmen branşı bulunamadı.')
        queryset = Question.objects.filter(language=instructor_branch)
    else:
        raise ExamPermissionError('Yetkiniz yok.')

    if level:
        level_clean = str(level).lower().replace('seviyesi', '').strip()
        queryset = queryset.filter(level__ad__icontains=level_clean)
    if is_reading is not None and is_reading != '':
        queryset = queryset.filter(is_reading=(str(is_reading).lower() == 'true'))
    if question_type:
        qt_clean = str(question_type).lower().replace('sınavı', '').replace('sinavi', '').strip()
        type_aliases = (
            (('grammar', 'gramer'), 'GRAMMAR'),
            (('reading', 'okuma'), 'READING'),
            (('listening', 'dinleme'), 'LISTENING'),
            (('writing', 'yazma'), 'WRITING'),
        )
        mapped_type = next(
            (code for aliases, code in type_aliases if any(alias in qt_clean for alias in aliases)),
            qt_clean,
        )
        if not any(alias in qt_clean for alias in ('placement', 'seviye tespit')):
            queryset = queryset.filter(question_type__icontains=mapped_type)
    if search:
        term = str(search).strip()
        if term:
            queryset = queryset.filter(text__icontains=term)

    return queryset.select_related('level').order_by('-id')


def admin_question_get(*, question_id, user, error_message):
    question = Question.objects.select_related('level').filter(id=question_id).first()
    if question is None:
        raise ExamNotFoundError('Soru bulunamadı.')
    if not instructor_can_access_object(obj=question, user=user):
        raise ExamPermissionError(error_message)
    return question


def admin_exam_list_queryset(*, user, language=None, search=None):
    user.refresh_from_db()
    if is_admin_user(user):
        queryset = LevelExam.objects.all()
        if language:
            canonical_lang = normalize_exam_language(language)
            if canonical_lang:
                queryset = queryset.filter(language=canonical_lang)
    elif getattr(user, 'user_type', None) == 'INSTRUCTOR':
        instructor_branch = instructor_branch_get(user=user)
        if instructor_branch is None:
            raise ExamPermissionError('Eğitmen branşı bulunamadı.')
        queryset = LevelExam.objects.filter(language=instructor_branch)
    else:
        raise ExamPermissionError('Yetkiniz yok.')

    if search:
        term = str(search).strip()
        if term:
            queryset = queryset.filter(title__icontains=term)

    return queryset.select_related('level').order_by('-id')


def admin_exam_detail_get(*, exam_id, user):
    exam = LevelExam.objects.select_related('level').filter(id=exam_id).first()
    if exam is None:
        raise ExamNotFoundError('Sınav bulunamadı.')
    if not instructor_can_access_object(obj=exam, user=user):
        raise ExamPermissionError(
            'Yetkisiz islem. Sadece kendi dilinize ait sinavlari goruntuleyebilirsiniz.'
        )
    questions = exam.questions.select_related('level').order_by('id')
    return exam, questions


def pending_text_answers_count_for_profiles(*, student_profiles):
    """Verilen öğrenci profillerine ait değerlendirme bekleyen açık uçlu cevap sayısını döndürür."""
    return (
        StudentAnswer.objects.filter(
            student__student_profile__in=student_profiles,
            score__isnull=True,
            text_answer__isnull=False,
        )
        .exclude(text_answer='')
        .count()
    )
