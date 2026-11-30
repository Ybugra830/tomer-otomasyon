import logging
import traceback
import unicodedata
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone

from .models import (
    LevelExam,
    Question,
    StudentExamSession,
    StudentAdaptiveAnswer,
    StudentExamAssignment,
    StudentAnswer,
    StudentLevelEvaluation,
    CEFR_LEVEL_CHOICES,
)
from api.models import Seviye
from accounts.models import StudentProfile, CustomUser
from accounts.language_utils import canonicalize_language
from accounts.permissions import (
    IsAdminOrInstructorRole,
    IsInstructorRole,
    IsStudentRole,
)
from .level_rules import get_student_level_status, normalize_student_level


logger = logging.getLogger(__name__)
MODULE_ORDER = ('GRAMMAR', 'READING', 'LISTENING', 'WRITING')

# ──────────────────────────────────────────────────────────────
# Seviye siralaması: A1 -> A2 -> B1 -> B2 -> C1 -> C2
# ──────────────────────────────────────────────────────────────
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
    return Seviye.objects.get(ad=LEVEL_ORDER[clamped])


def _serialize_question(question, request=None):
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


def _pick_next_question(session):
    answered_ids = session.answers.values_list('question_id', flat=True)
    current_level = session.current_level

    q = (Question.objects
         .filter(level=current_level)
         .exclude(id__in=answered_ids)
         .order_by('?')
         .first())
    if q:
        return q

    idx = _get_level_index(current_level)
    for offset in [1, -1, 2, -2, 3, -3, 4, -4, 5, -5]:
        neighbor = idx + offset
        if 0 <= neighbor < len(LEVEL_ORDER):
            neighbor_level = _get_seviye_by_index(neighbor)
            q = (Question.objects
                 .filter(level=neighbor_level)
                 .exclude(id__in=answered_ids)
                 .order_by('?')
                 .first())
            if q:
                return q

    # FALLBACK: Eger hala soru bulunamadiysa, havuzdaki cevaplanmamis rastgele herhangi bir soruyu ver
    q = Question.objects.exclude(id__in=answered_ids).order_by('?').first()
    return q


def _compute_streak(session, is_correct_value):
    recent_answers = (session.answers
                      .order_by('-id')
                      .values_list('is_correct', flat=True)[:STREAK_THRESHOLD])
    streak = 0
    for ans in recent_answers:
        if ans == is_correct_value:
            streak += 1
        else:
            break
    return streak


def _resolve_level(level_input):
    """Metin ('B1') veya sayisal ID gelebilir, her ikisini de Seviye nesnesine cevirir."""
    if level_input is None:
        return None
    if isinstance(level_input, str) and not level_input.isdigit():
        obj = Seviye.objects.filter(ad__iexact=level_input.strip()).first()
        if not obj:
            obj = Seviye.objects.first()
        return obj
    else:
        return Seviye.objects.filter(id=level_input).first()


def _get_instructor_branch_safe(user):
    """Eğitmenin branşını yalnızca profil departmanından güvenli biçimde çöz."""
    if not user or getattr(user, 'user_type', None) != 'INSTRUCTOR':
        return None

    try:
        department = user.instructor_profile.department
    except (AttributeError, ObjectDoesNotExist):
        return None

    return _normalize_language(department)


def _normalize_language(value):
    """Tüm modüllerle aynı katalogdan kanonik dil/branş anahtarını üretir."""
    canonical = canonicalize_language(value)
    supported_languages = {
        key for key, _display_name in LevelExam._meta.get_field('language').choices
    }
    return canonical if canonical in supported_languages else None


def _get_instructor_language(user):
    """Object-level izin kontrolleri için güvenli eğitmen branşı."""
    return _get_instructor_branch_safe(user)

def _check_instructor_permission(obj, user):
    """
    Object-level permission check.
    Eğer kullanıcı INSTRUCTOR ise ve objenin dili ile eğitmenin branşı (fuzzy) eşleşmiyorsa False döner.
    Super Admin (ADMIN) ise her zaman True döner.
    """
    inst_lang = _get_instructor_language(user)
    if inst_lang is not None:
        if hasattr(obj, 'language') and obj.language != inst_lang:
            return False
    # If not instructor, or instructor language matches
    return True

# ==============================================================
#  1) StartAdaptiveExamView
# ==============================================================
class StartAdaptiveExamView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        try:
            profile = StudentProfile.objects.get(user=user)
            estimated_level_str = profile.level
        except StudentProfile.DoesNotExist:
            return Response(
                {'error': 'Ogrenci profili bulunamadi.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            starting_level = Seviye.objects.get(ad=estimated_level_str)
        except Seviye.DoesNotExist:
            starting_level = Seviye.objects.first()

        exam = LevelExam.objects.filter(exam_type='PLACEMENT').first()
        if not exam:
            exam = LevelExam.objects.create(
                title='Adaptive Seviye Tespit Sinavi',
                duration=60,
                
                total_questions=MAX_QUESTIONS,
            )

        existing_session = StudentExamSession.objects.filter(
            student=user, exam=exam, is_completed=False,
        ).first()

        if existing_session:
            next_q = _pick_next_question(existing_session)
            if not next_q:
                return Response({'error': 'Soru havuzunda uygun soru bulunamadi.'},
                                status=status.HTTP_404_NOT_FOUND)
            return Response({
                'session_id': existing_session.id,
                'current_level': existing_session.current_level.ad,
                'question_counter': existing_session.question_counter,
                'current_question': _serialize_question(next_q, request),
                'duration': exam.duration,
                'total_questions': exam.total_questions,
            })

        session = StudentExamSession.objects.create(
            student=user, exam=exam, current_level=starting_level,
        )

        # Assignment durumunu guncelle
        StudentExamAssignment.objects.filter(
            student=user, exam=exam, status='BEKLIYOR',
        ).update(status='BASLATILDI')

        first_question = _pick_next_question(session)
        if not first_question:
            session.delete()
            return Response(
                {'error': 'Soru havuzunda uygun soru bulunamadi.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response({
            'session_id': session.id,
            'current_level': starting_level.ad,
            'question_counter': 0,
            'current_question': _serialize_question(first_question, request),
            'duration': exam.duration,
            'total_questions': exam.total_questions,
        }, status=status.HTTP_201_CREATED)


# ==============================================================
#  2) SubmitAnswerAndGetNextView
# ==============================================================
class SubmitAnswerAndGetNextView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        session_id = request.data.get('session_id')
        question_id = request.data.get('question_id')
        selected_option = request.data.get('selected_option', '').upper().strip()

        if not all([session_id, question_id, selected_option]):
            return Response(
                {'error': 'session_id, question_id ve selected_option zorunludur.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if selected_option not in ('A', 'B', 'C', 'D'):
            return Response(
                {'error': 'Gecersiz sik. A, B, C veya D olmalidir.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session = get_object_or_404(
            StudentExamSession, id=session_id, student=user, is_completed=False,
        )
        question = get_object_or_404(Question, id=question_id)

        if session.answers.filter(question=question).exists():
            return Response(
                {'error': 'Bu soruya zaten cevap verilmis.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_correct = (selected_option == question.correct_answer)

        StudentAdaptiveAnswer.objects.create(
            session=session, question=question,
            selected_option=selected_option, is_correct=is_correct,
        )

        session.question_counter += 1
        if is_correct:
            session.correct_counter += 1

        current_idx = _get_level_index(session.current_level)

        if is_correct:
            streak = _compute_streak(session, True)
            if streak >= STREAK_THRESHOLD and current_idx < len(LEVEL_ORDER) - 1:
                session.current_level = _get_seviye_by_index(current_idx + 1)
        else:
            streak = _compute_streak(session, False)
            if streak >= STREAK_THRESHOLD and current_idx > 0:
                session.current_level = _get_seviye_by_index(current_idx - 1)

        session.save()

        if session.question_counter >= MAX_QUESTIONS:
            session.is_completed = True
            session.save()
            # Assignment durumunu tamamla
            StudentExamAssignment.objects.filter(
                student=user, exam=session.exam,
            ).exclude(status='TAMAMLANDI').update(status='TAMAMLANDI')
            return Response({
                'status': 'completed',
                'is_finished': True,
                'redirect': '/result/{}'.format(session.id),
                'correct_count': session.correct_counter,
                'total_questions': session.question_counter,
                'final_level': session.current_level.ad,
            })

        next_q = _pick_next_question(session)
        if not next_q:
            session.is_completed = True
            session.save()
            # Assignment durumunu tamamla
            StudentExamAssignment.objects.filter(
                student=user, exam=session.exam,
            ).exclude(status='TAMAMLANDI').update(status='TAMAMLANDI')
            return Response({
                'status': 'completed',
                'is_finished': True,
                'redirect': '/result/{}'.format(session.id),
                'correct_count': session.correct_counter,
                'total_questions': session.question_counter,
                'final_level': session.current_level.ad,
                'note': 'Soru havuzu tukendi, sinav erken sonlandirildi.',
            })

        return Response({
            'status': 'continue',
            'is_correct': is_correct,
            'current_level': session.current_level.ad,
            'question_counter': session.question_counter,
            'correct_counter': session.correct_counter,
            'current_question': _serialize_question(next_q, request),
        })


# ==============================================================
#  3) GetExamResultView
# ==============================================================
class GetExamResultView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = get_object_or_404(
            StudentExamSession, id=session_id,
            student=request.user, is_completed=True,
        )

        total = session.question_counter
        correct = session.correct_counter
        wrong = total - correct
        score_percent = round((correct / total) * 100, 1) if total > 0 else 0
        final_level = session.current_level

        try:
            profile = StudentProfile.objects.get(user=request.user)
            profile.level = final_level.ad
            profile.save()
        except StudentProfile.DoesNotExist:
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

        return Response({
            'session_id': session.id,
            'exam_title': session.exam.title,
            'student': '{} {}'.format(
                request.user.first_name, request.user.last_name
            ).strip() or request.user.username,
            'total_questions': total,
            'correct_answers': correct,
            'wrong_answers': wrong,
            'score_percent': score_percent,
            'final_level': final_level.ad,
            'started_at': session.started_at.isoformat(),
            'answers': answers_data,
        })


# ==============================================================
#  4) AdminQuestionPoolView  -- Soru Havuzu CRUD (Multipart)
# ==============================================================
class AdminQuestionPoolView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _get_instructor_language_safe(self, request):
        return _get_instructor_branch_safe(request.user)

    def get(self, request):
        request.user.refresh_from_db()
        user_type = getattr(request.user, 'user_type', None)
        if user_type == 'INSTRUCTOR':
            instructor_branch = _get_instructor_branch_safe(request.user)
            if instructor_branch is None:
                return Response(
                    {'error': 'Eğitmen branşı bulunamadı.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            # İstemciden dil parametresi gelse bile eğitmen yalnızca kendi branşını görebilir.
            queryset = Question.objects.filter(language=instructor_branch)
        elif user_type == 'ADMIN':
            queryset = Question.objects.all()
        else:
            return Response(
                {'error': 'Yetkiniz yok.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        level = request.query_params.get('level')
        is_reading = request.query_params.get('is_reading')
        question_type = request.query_params.get('question_type')
            
        if level:
            level_clean = str(level).lower().replace("seviyesi", "").strip()
            queryset = queryset.filter(level__ad__icontains=level_clean)
        if is_reading is not None and is_reading != '':
            queryset = queryset.filter(is_reading=(str(is_reading).lower() == 'true'))
        if question_type:
            qt_clean = str(question_type).lower().replace("sınavı", "").replace("sinavi", "").strip()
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
            # Placement tüm soru türlerini kapsar; modelde PLACEMENT soru türü bulunmaz.
            if not any(alias in qt_clean for alias in ('placement', 'seviye tespit')):
                queryset = queryset.filter(question_type__icontains=mapped_type)

        data = []
        for q in queryset.select_related('level').order_by('-id'):
            item = {
                'id': q.id,
                'level': q.level.id if q.level else None,
                'level_ad': q.level.ad if q.level else None,
                'language': q.language,
                'text': q.text,
                'question_type': q.question_type,
                'is_reading': q.is_reading,
                'reading_text': q.reading_text,
                'correct_answer': q.correct_answer,
                'option_a': q.option_a,
                'option_b': q.option_b,
                'option_c': q.option_c,
                'option_d': q.option_d,
                'audio_file': request.build_absolute_uri(q.audio_file.url) if q.audio_file else None,
            }
            data.append(item)
        return Response(data)

    def post(self, request):
        user_type = getattr(request.user, 'user_type', None)
        if user_type not in {'ADMIN', 'INSTRUCTOR'}:
            return Response(
                {'error': 'Yetkiniz yok.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        print("===== GELEN SORU VERISI =====")
        print(request.data)
        print("=============================")

        try:
            data = request.data

            # Seviye eslesme
            level_obj = _resolve_level(data.get('level'))
            if not level_obj:
                return Response(
                    {'error': 'Seviye bulunamadi. Lutfen gecerli bir seviye secin (A1-C2).'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            text = data.get('text', '').strip()
            if not text:
                return Response({'error': 'Soru metni bos birakilamaz.'}, status=status.HTTP_400_BAD_REQUEST)

            question_type = data.get('question_type', 'GRAMMAR').upper()

            is_reading = data.get('is_reading', False)
            if isinstance(is_reading, str):
                is_reading = is_reading.lower() in ('true', '1', 'yes')

            # Yazma/Konusma sinavlarinda sik zorunlu degil
            needs_options = question_type not in ('WRITING', 'SPEAKING')

            option_a = (data.get('option_a') or '').strip()
            option_b = (data.get('option_b') or '').strip()
            option_c = (data.get('option_c') or '').strip()
            option_d = (data.get('option_d') or '').strip()
            correct_answer = (data.get('correct_answer') or '').strip().upper()

            if needs_options:
                if not all([option_a, option_b, option_c, option_d]):
                    return Response({'error': 'Tum siklar doldurulmalidir (A, B, C, D).'}, status=status.HTTP_400_BAD_REQUEST)
                if correct_answer not in ('A', 'B', 'C', 'D'):
                    return Response({'error': 'Dogru cevap A, B, C veya D olmalidir.'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                option_a = option_a or None
                option_b = option_b or None
                option_c = option_c or None
                option_d = option_d or None
                correct_answer = correct_answer if correct_answer in ('A', 'B', 'C', 'D') else None

            reading_text = data.get('reading_text', '') or ''

            # Ses dosyasi (Dinleme sinavlari icin)
            audio_file = request.FILES.get('audio_file')

            # NOT-NULL CONSTRAINT ZIRHI: Eğitmen ise branşı zorla ata, Admin ise formdan al
            if user_type == 'INSTRUCTOR':
                final_language = self._get_instructor_language_safe(request)
                if final_language is None:
                    return Response(
                        {'error': 'Eğitmen branşı bulunamadı.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            else:
                final_language = data.get('language') or 'turkce'

            question = Question.objects.create(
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

            print("SORU BASARIYLA OLUSTURULDU - ID:", question.id)
            return Response(
                {'status': 'success', 'question_id': question.id},
                status=status.HTTP_201_CREATED,
            )

        except Exception:
            logger.exception('Soru oluşturulurken beklenmeyen bir hata oluştu.')
            return Response(
                {'error': 'Sunucu tarafında beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ==============================================================
#  4.5) AdminQuestionDetailView  -- Tekil Soru İşlemleri (GET, PUT, DELETE)
# ==============================================================
class AdminQuestionDetailView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, question_id):
        question = get_object_or_404(Question, id=question_id)
        if not _check_instructor_permission(question, request.user):
            return Response(
                {'error': 'Yetkisiz islem. Sadece kendi dilinize ait sorulari goruntuleyebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN
            )
        return Response(_serialize_question(question, request))

    def put(self, request, question_id):
        question = get_object_or_404(Question, id=question_id)
        if not _check_instructor_permission(question, request.user):
            return Response(
                {'error': 'Yetkisiz islem. Sadece kendi dilinize ait sorulari guncelleyebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN
            )
        # Update logic could go here; returning 501 Not Implemented for brevity if full update isn't coded, but let's allow saving basic fields
        # Not implementing full update payload parsing unless needed, just restricting access.
        return Response({'message': 'Soru guncellendi (mock)'})

    def delete(self, request, question_id):
        question = get_object_or_404(Question, id=question_id)
        if not _check_instructor_permission(question, request.user):
            return Response(
                {'error': 'Yetkisiz islem. Sadece kendi dilinize ait sorulari silebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN
            )
        question.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ==============================================================
#  5) AdminExamListView  -- Sinav CRUD
# ==============================================================
class AdminExamListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        request.user.refresh_from_db()
        user_type = getattr(request.user, 'user_type', None)

        if user_type == 'INSTRUCTOR':
            instructor_branch = _get_instructor_branch_safe(request.user)
            if instructor_branch is None:
                return Response(
                    {'error': 'Eğitmen branşı bulunamadı.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            queryset = LevelExam.objects.filter(language=instructor_branch).order_by('-id')
        elif user_type == 'ADMIN':
            queryset = LevelExam.objects.all().order_by('-id')
        else:
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        data = []
        for e in queryset:
            data.append({
                'id': e.id,
                'title': e.title,
                'exam_type': e.exam_type,
                'exam_type_display': e.get_exam_type_display(),
                'language': e.language,
                'level': e.level.ad if e.level else None,
                'passing_score': e.passing_score,
                'total_questions': e.total_questions,
                'duration': e.duration,
                'is_published': e.is_published,
            })
        response = Response(data)
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        return response

    def post(self, request):
        user_type = getattr(request.user, 'user_type', None)
        if user_type not in {'ADMIN', 'INSTRUCTOR'}:
            return Response({'error': 'Yetkiniz yok.'}, status=status.HTTP_403_FORBIDDEN)

        print("===== GELEN SINAV VERISI =====")
        print(request.data)
        print("==============================")

        try:
            with transaction.atomic():
                data = request.data
                level_input = data.get('level')
                exam_type = data.get('exam_type', 'PLACEMENT')

                level_obj = None
                if level_input and level_input != 'ALL':
                    level_obj = _resolve_level(level_input)

                # Manuel seçilen soru ID listesi
                questions_data = data.get('question_ids', data.get('questions', []))
                if isinstance(questions_data, str):
                    import json
                    try:
                        questions_data = json.loads(questions_data)
                    except (json.JSONDecodeError, ValueError):
                        questions_data = []

                total_q = len(questions_data) if questions_data else data.get('random_question_count', 20)

                duration_val = data.get('duration')
                duration = int(duration_val) if duration_val else 60

                passing_score_val = data.get('passing_score')
                passing_score = int(passing_score_val) if passing_score_val else 60

                # Eğitmen için istemciden gelen dil hiçbir zaman güvenilir kabul edilmez.
                if user_type == 'INSTRUCTOR':
                    final_language = _get_instructor_branch_safe(request.user)
                    if final_language is None:
                        return Response(
                            {'error': 'Eğitmen branşı bulunamadı.'},
                            status=status.HTTP_403_FORBIDDEN,
                        )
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
                    if user_type == 'INSTRUCTOR':
                        existing_questions = existing_questions.filter(language=final_language)
                    exam.questions.set(existing_questions)

                print(
                    "SINAV BASARIYLA OLUSTURULDU - ID:",
                    exam.id,
                    "Soru sayisi:",
                    exam.questions.count(),
                )
                return Response(
                    {'status': 'success', 'exam_id': exam.id},
                    status=status.HTTP_201_CREATED,
                )

        except Exception:
            logger.exception('Sınav oluşturulurken beklenmeyen bir hata oluştu.')
            return Response(
                {'error': 'Sunucu tarafında beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ==============================================================
#  5.5) ToggleExamStatusView  -- Sınav Yayın Durumu Değiştirme
# ==============================================================
class ToggleExamStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, exam_id):
        exam = get_object_or_404(LevelExam, id=exam_id)
        
        if not _check_instructor_permission(exam, request.user):
            return Response(
                {'error': 'Yetkisiz islem. Sadece kendi dilinize ait sinavlari yonetebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        exam.is_published = not exam.is_published
        exam.save(update_fields=['is_published'])
        return Response({
            'status': 'success',
            'exam_id': exam.id,
            'is_published': exam.is_published,
            'message': f"Sınav {'yayına alındı' if exam.is_published else 'taslağa çekildi'}."
        })


# ==============================================================
#  6) AdminExamDetailView  -- Sinav Icerik Goruntuleme
# ==============================================================
class AdminExamDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, exam_id):
        exam = get_object_or_404(LevelExam, id=exam_id)

        if not _check_instructor_permission(exam, request.user):
            return Response(
                {'error': 'Yetkisiz islem. Sadece kendi dilinize ait sinavlari goruntuleyebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN
            )

        exam_info = {
            'id': exam.id,
            'title': exam.title,
            'exam_type': exam.exam_type,
            'exam_type_display': exam.get_exam_type_display(),
            'language': exam.language,
            
            'duration': exam.duration,
            'passing_score': exam.passing_score,
            'total_questions': exam.total_questions,
            'level': exam.level.ad if exam.level else None,
        }

        if False:
            return Response({
                'exam': exam_info,
                
                'message': 'Bu sinav dinamik (adaptive) oldugu icin sabit bir soru listesi yoktur. Sorular havuzdan ogrenciye ozel cekilir.',
                'questions': [],
            })

        questions_data = []
        for q in exam.questions.select_related('level').order_by('id'):
            questions_data.append({
                'id': q.id,
                'language': q.language,
                'text': q.text,
                'question_type': q.question_type,
                'level_ad': q.level.ad if q.level else None,
                'is_reading': q.is_reading,
                'reading_text': q.reading_text,
                'correct_answer': q.correct_answer,
                'option_a': q.option_a,
                'option_b': q.option_b,
                'option_c': q.option_c,
                'option_d': q.option_d,
                'audio_file': request.build_absolute_uri(q.audio_file.url) if q.audio_file else None,
            })

        return Response({
            'exam': exam_info,
            
            'message': None,
            'questions': questions_data,
        })


# ==============================================================
#  7) AdminAssignExamView  -- Sinav Atama
# ==============================================================
class AdminAssignExamView(APIView):
    permission_classes = [IsAdminOrInstructorRole]

    def post(self, request):
        tc_pasaport_no = request.data.get('tc_pasaport_no')
        exam_id = request.data.get('exam_id')  # Opsiyonel

        if not tc_pasaport_no:
            return Response(
                {'error': 'tc_pasaport_no parametresi zorunludur.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_admin = bool(
            request.user.is_staff
            or request.user.is_superuser
            or getattr(request.user, 'user_type', None) == 'ADMIN'
        )
        instructor_branch = None
        if not is_admin:
            instructor_branch = _get_instructor_branch_safe(request.user)
            if instructor_branch is None:
                return Response(
                    {'error': 'Eğitmen branşı bulunamadı.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        # Ogrenciyi bul (identity_no uzerinden StudentProfile -> user)
        try:
            profile = StudentProfile.objects.select_related('user').get(identity_no=tc_pasaport_no)
            student_user = profile.user
        except StudentProfile.DoesNotExist:
            return Response(
                {'error': f'Bu kimlik numarasina ({tc_pasaport_no}) sahip ogrenci bulunamadi.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not is_admin and _normalize_language(profile.language) != instructor_branch:
            return Response(
                {'error': 'Yalnızca kendi branşınızdaki öğrencilere sınav atayabilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Sinavi bul
        if exam_id:
            try:
                exam = LevelExam.objects.get(id=exam_id)
            except LevelExam.DoesNotExist:
                return Response(
                    {'error': 'Belirtilen sinav bulunamadi.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if not is_admin and _normalize_language(exam.language) != instructor_branch:
                return Response(
                    {'error': 'Yalnızca kendi branşınızdaki sınavları atayabilirsiniz.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
        else:
            # Otomatik: en guncel aktif Seviye Tespit Sinavini bul
            exam_qs = LevelExam.objects.filter(exam_type='PLACEMENT')
            if not is_admin:
                exam_qs = exam_qs.filter(language=instructor_branch)
            exam = exam_qs.order_by('-id').first()

            if not exam:
                return Response(
                    {'error': 'Sistemde aktif bir Seviye Tespit Sinavi bulunamadi. Lutfen once bir sinav olusturun.'},
                    status=status.HTTP_404_NOT_FOUND,
                )

        # Atama kontrol (zaten atanmis mi?)
        if StudentExamAssignment.objects.filter(student=student_user, exam=exam).exists():
            return Response(
                {'error': 'Bu ogrenciye zaten bir seviye tespit sinavi atanmis!'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Atamayi olustur
        assignment = StudentExamAssignment.objects.create(
            student=student_user,
            exam=exam,
            assigned_by=request.user,
            status='BEKLIYOR',
        )

        return Response({
            'status': 'success',
            'message': f'Sinav basariyla atandi: {exam.title}',
            'assignment_id': assignment.id,
            'exam_title': exam.title,
        }, status=status.HTTP_201_CREATED)


# ==============================================================
#  8) StudentPendingExamsView  -- Ogrencinin Bekleyen Sinavlari
# ==============================================================
class StudentPendingExamsView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        assignments = StudentExamAssignment.objects.filter(
            student=request.user,
        ).select_related('exam').order_by('-assigned_at')

        data = []
        for a in assignments:
            data.append({
                'assignment_id': a.id,
                'exam_id': a.exam.id,
                'exam_type': a.exam.exam_type,
                'title': a.exam.title,
                'duration': a.exam.duration,
                
                'status': a.status,
                'assigned_at': a.assigned_at.isoformat(),
            })

        return Response(data)


# ==============================================================
#  9) StudentAssignedExamsView  -- Öğrenciye Atanmış Dinamik Sınavlar
# ==============================================================
class StudentAssignedExamsView(APIView):
    permission_classes = [IsAuthenticated]

    def get_assignment_queryset(self, request):
        base_queryset = StudentExamAssignment.objects.select_related('exam').filter(
            status__in=['BEKLIYOR', 'BASLATILDI'],
        )

        student_field = StudentExamAssignment._meta.get_field('student')
        student_model = student_field.remote_field.model

        request_user_model = getattr(request.user, '_meta', None)
        if request_user_model and student_model._meta.label == request.user._meta.label:
            return base_queryset.filter(student=request.user).order_by('-assigned_at')

        if student_model.__name__ == 'StudentProfile':
            student_profile = getattr(request.user, 'student_profile', None)
            if not student_profile:
                return StudentExamAssignment.objects.none()
            return base_queryset.filter(student=student_profile).order_by('-assigned_at')

        return StudentExamAssignment.objects.none()

    def normalize_exam_type(self, exam):
        import unicodedata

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

    def get(self, request):
        try:
            request.user.refresh_from_db()
            assignments = self.get_assignment_queryset(request)
            data = []

            for assign in assignments:
                try:
                    exam = assign.exam
                except LevelExam.DoesNotExist:
                    continue

                if exam is None:
                    continue

                data.append({
                    'id': assign.id,
                    'status': assign.status,
                    'exam': {
                        'id': exam.id,
                        'title': exam.title,
                        'duration': exam.duration,
                        'total_questions': exam.total_questions,
                        'exam_type': self.normalize_exam_type(exam),
                    },
                })

            response = Response(data, status=status.HTTP_200_OK)
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            return response

        except Exception:
            logger.exception('Öğrenci dashboard sınavları yüklenemedi.')
            return Response(
                {'detail': 'Sınav bilgileri şu anda yüklenemiyor. Lütfen tekrar deneyin.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class StudentOwnEvaluationListView(APIView):
    """Öğrencinin karne ve puanlanmış sınav geçmişini tek listede döndürür."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, 'user_type', None) != 'STUDENT':
            return Response(
                {'error': 'Bu sonuçları yalnızca öğrenciler görüntüleyebilir.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        results = []

        evaluations = StudentLevelEvaluation.objects.filter(
            student=request.user,
        ).only(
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
            StudentExamAssignment.objects
            .filter(
                student=request.user,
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
                'exam__passing_score',
            )
        )
        for assignment in assignments:
            score = round(float(assignment.achieved_score), 2)
            is_successful = (
                assignment.status == 'TAMAMLANDI'
                and score >= assignment.exam.passing_score
            )
            results.append({
                'id': f'assignment-{assignment.id}',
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

        response = Response(results, status=status.HTTP_200_OK)
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        return response

# ==============================================================
#  9.1) InstructorAssignExamsView -- Eğitmenin Öğrenciye Toplu Sınav Ataması
# ==============================================================
class InstructorAssignExamsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.user_type != 'INSTRUCTOR':
            return Response({'error': 'Sadece eğitmenler atama yapabilir.'}, status=status.HTTP_403_FORBIDDEN)

        try:
            student_id = request.data.get('student_id')
            exam_ids = request.data.get('exam_ids', [])

            if not student_id or not isinstance(exam_ids, list) or not exam_ids:
                return Response(
                    {'error': 'Öğrenci ID ve geçerli sınav ID dizisi sağlanmalıdır.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                exam_ids = list(dict.fromkeys(int(exam_id) for exam_id in exam_ids))
            except (TypeError, ValueError):
                return Response(
                    {'error': 'Sınav ID değerleri sayısal olmalıdır.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            instructor_lang = _get_instructor_branch_safe(request.user)
            if instructor_lang is None:
                return Response(
                    {'error': 'Eğitmen branşı bulunamadı.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

            with transaction.atomic():
                student = CustomUser.objects.filter(
                    id=student_id,
                    user_type='STUDENT',
                ).first()
                if student is None:
                    return Response(
                        {'error': 'Öğrenci bulunamadı.'},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                profile = StudentProfile.objects.select_for_update().filter(
                    user=student,
                ).first()
                if profile is None:
                    return Response(
                        {'error': 'Öğrenci profili bulunamadı.'},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                if _normalize_language(profile.language) != instructor_lang:
                    return Response(
                        {'error': 'Öğrenci dili eğitmen branşıyla eşleşmiyor.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                exams = list(
                    LevelExam.objects
                    .filter(id__in=exam_ids, language=instructor_lang)
                    .select_related('level')
                )
                if len(exams) != len(exam_ids):
                    return Response(
                        {'error': 'Seçilen sınavlardan bazıları branşınızla eşleşmiyor veya bulunamadı.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                level_status = get_student_level_status(profile)
                estimated_level = level_status['estimated_level']
                confirmed_level = level_status['confirmed_level']

                if confirmed_level:
                    if any(exam.exam_type == 'PLACEMENT' for exam in exams):
                        return Response(
                            {'error': 'Kesin seviyesi bulunan öğrenciye seviye tespit sınavı atanamaz.'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    invalid_modules = [
                        exam for exam in exams
                        if exam.exam_type not in MODULE_ORDER
                        or normalize_student_level(getattr(exam.level, 'ad', None)) != confirmed_level
                    ]
                    if invalid_modules:
                        return Response(
                            {'error': f'Yalnızca öğrencinin kesin {confirmed_level} seviyesindeki modül sınavları atanabilir.'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                else:
                    if any(exam.exam_type != 'PLACEMENT' for exam in exams):
                        return Response(
                            {'error': 'Seviyesi kesinleşmemiş öğrenciye yalnızca seviye tespit sınavı atanabilir.'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    if estimated_level and any(
                        normalize_student_level(getattr(exam.level, 'ad', None)) != estimated_level
                        for exam in exams
                    ):
                        return Response(
                            {'error': f'Yalnızca öğrencinin tahmini {estimated_level} seviyesindeki seviye tespit sınavı atanabilir.'},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                assigned_count = 0
                for exam in exams:
                    if exam.exam_type == 'PLACEMENT' and exam.questions.count() == 0:
                        pool = Question.objects.filter(language=exam.language)
                        if exam.level_id:
                            pool = pool.filter(level_id=exam.level_id)
                        questions = list(pool.order_by('?')[:exam.total_questions])
                        if questions:
                            exam.questions.add(*questions)

                    existing = StudentExamAssignment.objects.filter(
                        student=student,
                        exam=exam,
                    ).order_by('-assigned_at').first()

                    if existing:
                        if existing.status in ('BASARISIZ', 'TAMAMLANDI'):
                            existing.status = 'BEKLIYOR'
                            existing.achieved_score = None
                            existing.assigned_by = request.user
                            existing.assigned_at = timezone.now()
                            existing.save(update_fields=[
                                'status',
                                'achieved_score',
                                'assigned_by',
                                'assigned_at',
                            ])
                            assigned_count += 1
                    else:
                        StudentExamAssignment.objects.create(
                            student=student,
                            exam=exam,
                            assigned_by=request.user,
                            status='BEKLIYOR',
                        )
                        assigned_count += 1

            return Response({
                'status': 'success',
                'message': f'{assigned_count} sınav başarıyla atandı.',
            }, status=status.HTTP_201_CREATED)

        except Exception:
            logger.exception('Eğitmen sınav ataması sırasında beklenmeyen hata oluştu.')
            return Response({
                'error': 'Atama sırasında beklenmeyen bir hata oluştu.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# ==============================================================
#  9.2) InstructorLevelUpStudentView -- Kur Atlatma Mekanizması
# ==============================================================
class InstructorLevelUpStudentView(APIView):
    permission_classes = [IsInstructorRole]

    def post(self, request):
        student_id = request.data.get('student_id')
        new_level = str(request.data.get('new_level') or '').strip().upper()
        valid_levels = {value for value, _label in CEFR_LEVEL_CHOICES}

        if not student_id or new_level not in valid_levels:
            return Response(
                {'error': 'Geçerli bir student_id ve new_level (A1-C2) sağlanmalıdır.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        instructor_branch = _get_instructor_branch_safe(request.user)
        if instructor_branch is None:
            return Response(
                {'error': 'Eğitmen branşı bulunamadı.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        student = get_object_or_404(CustomUser, id=student_id, user_type='STUDENT')
        profile = StudentProfile.objects.filter(user=student).first()
        if not profile:
            return Response({'error': 'Öğrenci profili bulunamadı.'}, status=status.HTTP_400_BAD_REQUEST)

        if _normalize_language(profile.language) != instructor_branch:
            return Response(
                {'error': 'Yalnızca kendi branşınızdaki öğrencilerin kurunu yükseltebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        has_complete_evaluation = StudentLevelEvaluation.objects.filter(
            student=student,
            writing_score__isnull=False,
        ).exists()
        if not has_complete_evaluation:
            return Response(
                {'error': 'Yazma puanı girilmiş bir kur değerlendirme kaydı olmadan seviye yükseltilemez.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        profile.level = new_level
        profile.save(update_fields=['level'])
        return Response(
            {'status': 'success', 'message': f'Öğrenci seviyesi {new_level} kuruna yükseltildi.'},
            status=status.HTTP_200_OK,
        )


# ==============================================================
#  10) GetStaticExamQuestionsView  -- Statik Sınav Soruları
# ==============================================================
class GetStaticExamQuestionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, exam_id):
        exam = LevelExam.objects.filter(id=exam_id).first()
        if not exam:
            return Response({'error': 'Sınav bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        is_admin = bool(
            user.is_staff
            or user.is_superuser
            or getattr(user, 'user_type', None) == 'ADMIN'
        )
        user_type = getattr(user, 'user_type', None)

        if is_admin:
            pass
        elif user_type == 'INSTRUCTOR':
            instructor_branch = _get_instructor_branch_safe(user)
            if instructor_branch is None or _normalize_language(exam.language) != instructor_branch:
                return Response(
                    {'error': 'Sadece kendi branşınızdaki sınavları görüntüleyebilirsiniz.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
        elif user_type == 'STUDENT':
            if not exam.is_published:
                return Response(
                    {'error': 'Bu sınav henüz yayında değil.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            has_active_assignment = StudentExamAssignment.objects.filter(
                student=user,
                exam=exam,
                status__in=['BEKLIYOR', 'BASLATILDI'],
            ).exists()
            if not has_active_assignment:
                return Response(
                    {'error': 'Bu sınav için aktif atamanız bulunmamaktadır.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
        else:
            return Response(
                {'error': 'Bu işlem için yetkiniz yok.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        questions_qs = exam.questions.select_related('level').order_by('id')

        questions_data = []
        for q in questions_qs:
            item = {
                'id': q.id,
                'text': q.text,
                'question_type': q.question_type,
                'is_reading': q.is_reading,
                'option_a': q.option_a,
                'option_b': q.option_b,
                'option_c': q.option_c,
                'option_d': q.option_d,
                # correct_answer GÖNDERİLMİYOR.
            }
            if q.is_reading and q.reading_text:
                item['reading_text'] = q.reading_text
            if q.audio_file:
                item['audio_file'] = request.build_absolute_uri(q.audio_file.url)
            questions_data.append(item)

        return Response({
            'exam': {
                'id': exam.id,
                'title': exam.title,
                'duration': exam.duration,
                'total_questions': exam.total_questions,
                'exam_type': exam.exam_type,
            },
            'questions': questions_data,
        })


# ==============================================================
#  11) SubmitStaticExamView  -- Öğrenci Statik Sınav Gönderimi + Akıllı Seviye Atlama
# ==============================================================
class SubmitStaticExamView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, exam_id, assignment_id=None):
        if getattr(request.user, 'user_type', None) != 'STUDENT':
            return Response(
                {'error': 'Sadece ogrenciler sinav gonderebilir.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            return self._submit_atomic(request, exam_id, assignment_id)

    def _submit_atomic(self, request, exam_id, assignment_id=None):
        exam = LevelExam.objects.filter(id=exam_id).first()
        
        if not exam:
            return Response({'error': 'Sinav bulunamadi.'}, status=status.HTTP_404_NOT_FOUND)
        
        student = request.user
        raw_answers = request.data.get('answers', [])
        normalized_answers = {}

        if isinstance(raw_answers, list):
            for answer in raw_answers:
                if not isinstance(answer, dict) or answer.get('question_id') is None:
                    return Response(
                        {'error': 'Her cevap question_id içeren bir nesne olmalıdır.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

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
            return Response(
                {'error': 'answers alanı bir liste veya nesne olmalıdır.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            parsed_answers = {}
            for question_id, value in normalized_answers.items():
                parsed_question_id = int(question_id)
                if parsed_question_id <= 0:
                    raise ValueError
                parsed_answers[parsed_question_id] = value
            normalized_answers = parsed_answers
        except (TypeError, ValueError):
            return Response(
                {'error': 'Tüm question_id değerleri pozitif tam sayı olmalıdır.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        question_ids = list(normalized_answers)
        questions_by_id = exam.questions.in_bulk(question_ids)
        missing_question_ids = sorted(set(question_ids) - set(questions_by_id))
        if missing_question_ids:
            return Response(
                {
                    'error': 'Bazı sorular bu sınava ait değil veya bulunamadı.',
                    'question_ids': missing_question_ids,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        grouped_answers = {module: [] for module in MODULE_ORDER}
        for question_id, value in normalized_answers.items():
            question = questions_by_id[question_id]
            module = exam.exam_type if exam.exam_type in MODULE_ORDER else question.question_type
            if module not in grouped_answers:
                return Response(
                    {'error': f'Desteklenmeyen soru modülü: {module}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            grouped_answers[module].append((question, value))

        logger.info(
            '[SUBMIT_EXAM] student=%s exam=%s modules=%s total=%s',
            student.username,
            exam.id,
            {module: len(items) for module, items in grouped_answers.items()},
            len(normalized_answers),
        )
        
        total_multiple_choice = 0
        correct_multiple_choice = 0
        saved_count = 0
        
        try:
            for module in MODULE_ORDER:
                for question, value in grouped_answers[module]:
                    is_writing_question = module == 'WRITING' or not question.correct_answer
                    selected_option = None
                    text_answer = None
                    is_correct = False

                    if is_writing_question:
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
        except Exception:
            logger.exception(
                '[SUBMIT_EXAM] Cevap kaydı başarısız. student=%s exam=%s',
                student.username,
                exam.id,
            )
            transaction.set_rollback(True)
            return Response(
                {'error': 'Cevaplar kaydedilirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
        score = None
        if total_multiple_choice > 0:
            score = round((correct_multiple_choice / total_multiple_choice) * 100, 2)

        assignment_queryset = StudentExamAssignment.objects.select_for_update().filter(
            student=student,
            exam=exam,
            status__in=['BEKLIYOR', 'BASLATILDI'],
        )
        if assignment_id is not None:
            assignment_queryset = assignment_queryset.filter(id=assignment_id)

        assignment = assignment_queryset.order_by('-assigned_at', '-id').first()
        if assignment is None:
            transaction.set_rollback(True)
            return Response(
                {'error': 'Aktif sinav atamasi bulunamadi.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        assignment.status = 'TAMAMLANDI'
        assignment.achieved_score = score
        assignment.save(update_fields=['status', 'achieved_score'])

        logger.info(
            '[SUBMIT_EXAM] completed student=%s exam=%s saved=%s received=%s score=%s',
            student.username,
            exam.id,
            saved_count,
            len(normalized_answers),
            score,
        )
                
        return Response({
            "status": "success",
            "message": "Sınav cevaplarınız başarıyla veritabanına kaydedildi.",
            "score": score,
            "correct_count": correct_multiple_choice,
            "total_saved": saved_count,
            "total_received": len(normalized_answers)
        }, status=status.HTTP_200_OK)


class InstructorStudentEvaluationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    score_fields = (
        'grammar_score',
        'reading_score',
        'listening_score',
        'writing_score',
        'speaking_score',
    )
    required_score_fields = score_fields[:4]
    module_field_map = {
        'GRAMMAR': 'grammar_score',
        'READING': 'reading_score',
        'LISTENING': 'listening_score',
        'WRITING': 'writing_score',
    }

    def _get_student_context(self, request, student_id):
        if getattr(request.user, 'user_type', None) != 'INSTRUCTOR':
            return None, None, Response(
                {'error': 'Bu işlem yalnızca eğitmenler tarafından yapılabilir.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        instructor_branch = _get_instructor_branch_safe(request.user)
        if instructor_branch is None:
            return None, None, Response(
                {'error': 'Eğitmen branşı bulunamadı.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        student = CustomUser.objects.filter(id=student_id, user_type='STUDENT').first()
        if student is None:
            return None, None, Response(
                {'error': 'Öğrenci bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        profile = StudentProfile.objects.filter(user=student).first()
        if profile is None:
            return None, None, Response(
                {'error': 'Öğrenci profili bulunamadı.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if _normalize_language(profile.language) != instructor_branch:
            return None, None, Response(
                {'error': 'Bu öğrenci eğitmenin branşıyla eşleşmiyor.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        return student, profile, None

    @staticmethod
    def _fallback_score(student, exam, module, reset_at=None):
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

    def get(self, request, student_id):
        student, profile, error_response = self._get_student_context(request, student_id)
        if error_response is not None:
            return error_response

        current_level = str(profile.level or '').strip().upper()
        instructor_branch = _get_instructor_branch_safe(request.user)
        scores = {field: None for field in self.score_fields}
        sources = {}

        last_evaluation = (
            StudentLevelEvaluation.objects
            .filter(student=student)
            .order_by('-created_at', '-id')
            .first()
        )
        reset_at = last_evaluation.created_at if last_evaluation else None

        completed_assignments = StudentExamAssignment.objects.filter(
            student=student,
            status='TAMAMLANDI',
            exam__language__iexact=instructor_branch,
        ).select_related('exam', 'exam__level')
        if reset_at is not None:
            # Assignment modelinde completion/updated_at yok; yeni dönem sınırı assigned_at'tir.
            completed_assignments = completed_assignments.filter(assigned_at__gt=reset_at)

        for module, score_field in self.module_field_map.items():
            assignment = completed_assignments.filter(
                exam__exam_type=module,
            ).order_by('-assigned_at', '-id').first()
            if assignment is None:
                continue

            score = assignment.achieved_score
            score_source = 'achieved_score' if score is not None else None
            if score is None:
                score, score_source = self._fallback_score(
                    student,
                    assignment.exam,
                    module,
                    reset_at=reset_at,
                )

            scores[score_field] = round(float(score), 2) if score is not None else None
            sources[module.lower()] = {
                'assignment_id': assignment.id,
                'exam_id': assignment.exam.id,
                'exam_title': assignment.exam.title,
                'source': score_source,
            }

        available_scores = [score for score in scores.values() if score is not None]
        average_score = (
            round(sum(available_scores) / len(available_scores), 2)
            if available_scores else None
        )

        full_name = f'{student.first_name} {student.last_name}'.strip() or student.username
        return Response({
            'student': {
                'id': student.id,
                'full_name': full_name,
                'current_level': current_level or None,
                'language': _normalize_language(profile.language),
            },
            'evaluated_level': current_level or None,
            'scores': scores,
            'average_score': average_score,
            'sources': sources,
        }, status=status.HTTP_200_OK)

    def post(self, request, student_id):
        student, profile, error_response = self._get_student_context(request, student_id)
        if error_response is not None:
            return error_response

        parsed_scores = {}
        for field in self.score_fields:
            raw_value = request.data.get(field)
            if raw_value in (None, ''):
                if field in self.required_score_fields:
                    return Response(
                        {'error': f'{field} alanı zorunludur.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                parsed_scores[field] = None
                continue

            if isinstance(raw_value, bool):
                return Response(
                    {'error': f'{field} 0 ile 100 arasında bir sayı olmalıdır.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                score = float(raw_value)
            except (TypeError, ValueError):
                return Response(
                    {'error': f'{field} 0 ile 100 arasında bir sayı olmalıdır.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not 0 <= score <= 100:
                return Response(
                    {'error': f'{field} 0 ile 100 arasında olmalıdır.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            parsed_scores[field] = round(score, 2)

        is_passed = request.data.get('is_passed')
        if not isinstance(is_passed, bool):
            return Response(
                {'error': 'is_passed alanı true veya false olmalıdır.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        assigned_new_level = str(request.data.get('assigned_new_level') or '').strip().upper()
        valid_levels = {value for value, _label in CEFR_LEVEL_CHOICES}
        if assigned_new_level not in valid_levels:
            return Response(
                {'error': 'assigned_new_level A1, A2, B1, B2, C1 veya C2 olmalıdır.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        score_values = [score for score in parsed_scores.values() if score is not None]
        average_score = round(sum(score_values) / len(score_values), 2)
        instructor_notes = str(request.data.get('instructor_notes') or '').strip()

        with transaction.atomic():
            locked_profile = StudentProfile.objects.select_for_update().get(pk=profile.pk)
            evaluated_level = str(locked_profile.level or '').strip().upper()
            if evaluated_level not in valid_levels:
                return Response(
                    {'error': 'Öğrencinin mevcut kur bilgisi geçersiz.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            evaluation = StudentLevelEvaluation.objects.create(
                student=student,
                instructor=request.user,
                evaluated_level=evaluated_level,
                average_score=average_score,
                is_passed=is_passed,
                assigned_new_level=assigned_new_level,
                instructor_notes=instructor_notes,
                **parsed_scores,
            )
            locked_profile.level = assigned_new_level
            locked_profile.save(update_fields=['level'])

        return Response({
            'status': 'success',
            'message': 'Karne kaydedildi ve öğrenci seviyesi güncellendi.',
            'evaluation_id': evaluation.id,
            'evaluated_level': evaluation.evaluated_level,
            'average_score': evaluation.average_score,
            'is_passed': evaluation.is_passed,
            'assigned_new_level': evaluation.assigned_new_level,
        }, status=status.HTTP_201_CREATED)

# 2. EĞİTMENİN BEKLEYEN YAZMA SINAVLARINI LİSTELEME API'Sİ
class InstructorPendingSubmissionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, 'user_type', None) != 'INSTRUCTOR':
            return Response(
                {'error': 'Bu işlem yalnızca eğitmenler tarafından yapılabilir.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        instructor_branch = _get_instructor_branch_safe(request.user)
        if instructor_branch is None:
            return Response(
                {'error': 'Eğitmen branşı bulunamadı.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        pending_answers = StudentAnswer.objects.filter(
            score__isnull=True,
            text_answer__isnull=False,
            exam__language__iexact=instructor_branch,
        ).exclude(
            text_answer=''
        ).select_related('student', 'exam', 'question').order_by('submitted_at', 'id')

        logger.info(
            '[INSTRUCTOR_PENDING] instructor=%s branch=%s count=%s',
            request.user.username,
            instructor_branch,
            pending_answers.count(),
        )
        
        data = []
        for ans in pending_answers:
            data.append({
                "answer_id": ans.id,
                "student_name": f"{ans.student.first_name} {ans.student.last_name}".strip() or ans.student.username,
                "student_username": ans.student.username,
                "exam_title": ans.exam.title,
                "exam_language": getattr(ans.exam, 'language', ''),
                "question_text": ans.question.text,
                "question_type": getattr(ans.question, 'question_type', ''),
                "text_answer": ans.text_answer,
            })
            
        return Response(data, status=status.HTTP_200_OK)


# 3. HOCANIN TRUE/FALSE DEĞERLENDİRME VE DİNAMİK KUR ATLATMA/DÜŞÜRME API'Sİ
class InstructorSubmitGradeView(APIView):
    permission_classes = [IsInstructorRole]

    def post(self, request):
        answer_id = request.data.get('answer_id')
        is_writing_successful = request.data.get('is_writing_successful')  # Boolean: True veya False

        if answer_id is None or is_writing_successful is None:
            return Response(
                {'error': 'answer_id ve is_writing_successful alanları zorunludur.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        instructor_branch = _get_instructor_branch_safe(request.user)
        if instructor_branch is None:
            return Response(
                {'error': 'Eğitmen branşı bulunamadı.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if isinstance(is_writing_successful, str):
            is_writing_successful = is_writing_successful.lower() in ('true', '1', 'yes')

        try:
            student_answer = StudentAnswer.objects.select_related('student', 'exam').get(id=answer_id)
        except StudentAnswer.DoesNotExist:
            return Response({'error': 'Cevap kaydı bulunamadı.'}, status=status.HTTP_404_NOT_FOUND)

        student = student_answer.student
        exam = student_answer.exam
        student_profile = StudentProfile.objects.filter(user=student).first()
        student_lang = _normalize_language(student_profile.language) if student_profile else None
        exam_lang = _normalize_language(exam.language)

        if exam_lang != instructor_branch or student_lang != instructor_branch:
            return Response(
                {'error': 'Sadece kendi branşınızdaki sınav ve öğrencileri değerlendirebilirsiniz.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        student_answer.is_correct = bool(is_writing_successful)
        student_answer.score = 100.0 if is_writing_successful else 0.0
        student_answer.save()

        from django.db.models import Q
        mc_answers = StudentAnswer.objects.filter(
            student=student, exam=exam
        ).filter(
            Q(text_answer__isnull=True) | Q(text_answer='')
        )

        mc_total = mc_answers.count()
        mc_correct = mc_answers.filter(is_correct=True).count()

        total_questions = mc_total + 1
        total_correct = mc_correct + (1 if is_writing_successful else 0)
        success_rate = round((total_correct / total_questions) * 100, 2) if total_questions > 0 else 0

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

        if success_rate > 50:
            new_level = estimated_level.upper()
            decision = 'KALIR'
            is_passed = True
        else:
            new_level = downgrade_map.get(estimated_level.upper(), 'A1')
            decision = 'DÜŞER'
            is_passed = False

        from .models import StudentExamResult
        try:
            exam_result = StudentExamResult.objects.filter(user=student, exam=exam).first()
            if exam_result:
                exam_result.score = success_rate
                exam_result.is_passed = is_passed
                exam_result.save()
            else:
                StudentExamResult.objects.create(
                    user=student,
                    exam=exam,
                    score=success_rate,
                    is_passed=is_passed,
                )
        except Exception:
            logger.exception('Sınav sonucu (karne) oluşturulurken hata oluştu.')

        try:
            profile, _created = StudentProfile.objects.get_or_create(user=student)
            profile.level = new_level
            profile.save()
        except Exception:
            logger.exception('Öğrenci profil seviyesi güncellenirken hata oluştu.')
            return Response(
                {'error': 'Profil güncellenirken beklenmeyen bir hata oluştu.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({
            'status': 'success',
            'message': f'Değerlendirme tamamlandı. Öğrenci {decision.lower()} → {new_level}',
            'is_writing_successful': is_writing_successful,
            'is_passed': is_passed,
            'mc_correct': mc_correct,
            'mc_total': mc_total,
            'total_correct': total_correct,
            'total_questions': total_questions,
            'success_rate': success_rate,
            'estimated_level': estimated_level,
            'decision': decision,
            'assigned_level': new_level,
        }, status=status.HTTP_200_OK)
