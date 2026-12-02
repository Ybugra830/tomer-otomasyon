from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import CustomUser
from analytics.models import ExperimentEventLog
from communications.models import Announcement
from education.models import CourseMaterial, MaterialCategory
from exams.models import (
    LevelExam,
    Question,
    StudentAnswer,
    StudentExamAssignment,
    StudentExamResult,
    StudentExamSession,
    StudentLevelEvaluation,
)

LOADTEST_PREFIX = 'loadtest_'
LOADTEST_TITLE_PREFIX = '[LOADTEST]'


class Command(BaseCommand):
    help = 'Yalnızca loadtest_ ve [LOADTEST] ön ekli sentetik yük testi kayıtlarını güvenli biçimde siler.'

    @transaction.atomic
    def handle(self, *args, **options):
        loadtest_users = CustomUser.objects.filter(username__startswith=LOADTEST_PREFIX)
        loadtest_user_ids = list(loadtest_users.values_list('id', flat=True))

        # 1. Deney olay günlükleri (sadece loadtest_ kullanıcılarına ait)
        logs_deleted, _ = ExperimentEventLog.objects.filter(
            actor_id__in=loadtest_user_ids
        ).delete()

        # 2. Sınav cevapları, sonuçları, oturumları, değerlendirmeleri ve atamaları
        answers_deleted, _ = StudentAnswer.objects.filter(
            student_id__in=loadtest_user_ids
        ).delete()
        results_deleted, _ = StudentExamResult.objects.filter(
            user_id__in=loadtest_user_ids
        ).delete()
        sessions_deleted, _ = StudentExamSession.objects.filter(
            student_id__in=loadtest_user_ids
        ).delete()
        evals_deleted, _ = StudentLevelEvaluation.objects.filter(
            student_id__in=loadtest_user_ids
        ).delete()
        assignments_deleted, _ = StudentExamAssignment.objects.filter(
            student_id__in=loadtest_user_ids
        ).delete()

        # 3. [LOADTEST] sınavları ve soruları
        exams_deleted, _ = LevelExam.objects.filter(
            title__startswith=LOADTEST_TITLE_PREFIX
        ).delete()
        questions_deleted, _ = Question.objects.filter(
            text__startswith=LOADTEST_TITLE_PREFIX
        ).delete()

        # 4. [LOADTEST] materyaller (diskteki dosyalarıyla) ve kategori
        materials_qs = CourseMaterial.objects.filter(
            title__startswith=LOADTEST_TITLE_PREFIX
        )
        for mat in materials_qs:
            if mat.file:
                mat.file.delete(save=False)
        materials_deleted, _ = materials_qs.delete()
        categories_deleted, _ = MaterialCategory.objects.filter(
            name__startswith=LOADTEST_TITLE_PREFIX
        ).delete()

        # 5. [LOADTEST] duyurular
        announcements_deleted, _ = Announcement.objects.filter(
            title__startswith=LOADTEST_TITLE_PREFIX
        ).delete()

        # 6. Yalnızca loadtest_ ön ekli kullanıcılar (StudentProfile, InstructorProfile, JWT token cascade silinir)
        users_deleted, _ = loadtest_users.delete()

        self.stdout.write(
            self.style.SUCCESS(
                'Yük testi sentetik kayıtları temizlendi: '
                f'users={users_deleted}, assignments={assignments_deleted}, '
                f'answers={answers_deleted}, results={results_deleted}, '
                f'sessions={sessions_deleted}, evals={evals_deleted}, '
                f'exams={exams_deleted}, questions={questions_deleted}, '
                f'materials={materials_deleted}, categories={categories_deleted}, '
                f'announcements={announcements_deleted}, event_logs={logs_deleted}'
            )
        )
