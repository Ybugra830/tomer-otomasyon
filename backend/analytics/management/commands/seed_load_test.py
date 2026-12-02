from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import CustomUser, InstructorProfile, StudentProfile
from api.models import Seviye
from communications.models import Announcement
from education.models import CourseMaterial, MaterialCategory
from exams.models import LevelExam, Question, StudentExamAssignment


LOADTEST_PREFIX = 'loadtest_'
LOADTEST_TITLE_PREFIX = '[LOADTEST]'
LOADTEST_PASSWORD = 'LoadTest2026!'


class Command(BaseCommand):
    help = '100+ eşzamanlı kullanıcı yük testi için sentetik öğrenciler, sınavlar, materyaller ve duyurular oluşturur.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=120,
            help='Oluşturulacak sentetik öğrenci sayısı (varsayılan: 120).',
        )
        parser.add_argument(
            '--password',
            type=str,
            default=LOADTEST_PASSWORD,
            help='Sentetik öğrenciler için ortak test parolası.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        count = max(1, int(options['count']))
        raw_password = options['password']
        hashed_password = make_password(raw_password)

        # 1. Sözlük seviyesi (A1)
        level_a1, _ = Seviye.objects.get_or_create(ad='A1')

        # 2. Sentetik eğitmen (duyuru ve materyal sahibi)
        instructor, created_inst = CustomUser.objects.get_or_create(
            username=f'{LOADTEST_PREFIX}instructor',
            defaults={
                'first_name': 'LoadTest',
                'last_name': 'Eğitmen',
                'email': 'loadtest_instructor@synthetic.tomer.local',
                'user_type': 'INSTRUCTOR',
                'is_active': True,
                'password': hashed_password,
            },
        )
        if not created_inst:
            instructor.user_type = 'INSTRUCTOR'
            instructor.is_active = True
            instructor.password = hashed_password
            instructor.save(update_fields=['user_type', 'is_active', 'password'])

        InstructorProfile.objects.update_or_create(
            user=instructor,
            defaults={
                'sicil_no': 'LT-INST-001',
                'department': 'turkce',
            },
        )

        # 3. Örnek yayınlanmış statik sınav ve 5 çoktan seçmeli soru
        exam, _ = LevelExam.objects.update_or_create(
            title=f'{LOADTEST_TITLE_PREFIX} Türkçe A1 Seviye Tespit Sınavı',
            defaults={
                'exam_type': 'PLACEMENT',
                'language': 'turkce',
                'level': level_a1,
                'duration': 45,
                'passing_score': 60,
                'is_published': True,
                'total_questions': 5,
            },
        )

        questions = []
        for idx in range(1, 6):
            question, _ = Question.objects.update_or_create(
                text=f'{LOADTEST_TITLE_PREFIX} Soru {idx}: Aşağıdakilerden hangisi doğrudur?',
                defaults={
                    'level': level_a1,
                    'language': 'turkce',
                    'question_type': 'GRAMMAR',
                    'is_reading': False,
                    'option_a': f'Doğru Seçenek {idx}',
                    'option_b': f'Yanlış Seçenek B-{idx}',
                    'option_c': f'Yanlış Seçenek C-{idx}',
                    'option_d': f'Yanlış Seçenek D-{idx}',
                    'correct_answer': 'A',
                },
            )
            questions.append(question)
        exam.questions.set(questions)

        # 4. Ders materyali kategorisi ve 2 örnek materyal
        category, _ = MaterialCategory.objects.get_or_create(
            name=f'{LOADTEST_TITLE_PREFIX} PDF Kaynaklar',
            defaults={'icon_type': 'pdf'},
        )
        for idx in range(1, 3):
            material_title = f'{LOADTEST_TITLE_PREFIX} Türkçe A1 Ders Notu {idx}'
            material, created_mat = CourseMaterial.objects.get_or_create(
                title=material_title,
                defaults={
                    'category': category,
                    'language': 'turkce',
                    'level': 'A1',
                    'file_size': '12 KB',
                    'uploaded_by': instructor,
                },
            )
            if created_mat or not material.file:
                material.file.save(
                    f'loadtest_material_{idx}.pdf',
                    ContentFile(b'%PDF-1.4\n% LoadTest synthetic material\n'),
                    save=True,
                )

        # 5. Örnek duyurular (1 sistem geneli, 1 eğitmen branş duyurusu)
        Announcement.objects.update_or_create(
            title=f'{LOADTEST_TITLE_PREFIX} Sistem Geneli Yük Testi Duyurusu',
            defaults={
                'instructor': instructor,
                'content': 'Bu kayıt yük testi için üretilmiş sentetik sistem duyurusudur.',
                'is_system_wide': True,
                'target_role': 'STUDENT',
                'priority': 'normal',
                'target_student': None,
            },
        )
        Announcement.objects.update_or_create(
            title=f'{LOADTEST_TITLE_PREFIX} Türkçe Branşı Sınav Bilgilendirmesi',
            defaults={
                'instructor': instructor,
                'content': 'Bu kayıt yük testi için üretilmiş sentetik branş duyurusudur.',
                'is_system_wide': False,
                'target_role': 'STUDENT',
                'priority': 'urgent',
                'target_student': None,
            },
        )

        # 6. Sentetik öğrenciler (loadtest_001 .. loadtest_N) ve aktif sınav atamaları
        created_students = 0
        updated_students = 0
        assignments_reset = 0

        for idx in range(1, count + 1):
            username = f'{LOADTEST_PREFIX}{idx:03d}'
            identity_no = f'LT{idx:09d}'
            user, created = CustomUser.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': 'LoadTest',
                    'last_name': f'Öğrenci {idx:03d}',
                    'email': f'{username}@synthetic.tomer.local',
                    'user_type': 'STUDENT',
                    'is_active': True,
                    'is_first_login': False,
                    'password': hashed_password,
                },
            )
            if created:
                created_students += 1
            else:
                updated_students += 1
                user.user_type = 'STUDENT'
                user.is_active = True
                user.password = hashed_password
                user.save(update_fields=['user_type', 'is_active', 'password'])

            StudentProfile.objects.update_or_create(
                user=user,
                defaults={
                    'application_type': 'KURS',
                    'education_mode': 'CEVRIM_ICI',
                    'language': 'turkce',
                    'level': 'A1',
                    'identity_type': 'TC',
                    'nationality': 'TR',
                    'identity_no': identity_no,
                    'father_name': 'Sentetik',
                    'mother_name': 'Sentetik',
                    'place_of_birth': 'Test',
                    'phone': f'0555{idx:07d}',
                    'email_address': f'{username}@synthetic.tomer.local',
                    'is_approved': True,
                    'approval_status': 'ONAYLANDI',
                },
            )

            existing_assignment = (
                StudentExamAssignment.objects.filter(student=user, exam=exam)
                .order_by('-assigned_at', '-id')
                .first()
            )
            if existing_assignment is None:
                StudentExamAssignment.objects.create(
                    student=user,
                    exam=exam,
                    status='BEKLIYOR',
                )
                assignments_reset += 1
            elif existing_assignment.status != 'BEKLIYOR':
                existing_assignment.status = 'BEKLIYOR'
                existing_assignment.achieved_score = None
                existing_assignment.save(update_fields=['status', 'achieved_score'])
                assignments_reset += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Yük testi sentetik verisi hazır: {count} öğrenci '
                f'(yeni: {created_students}, güncellenen: {updated_students}), '
                f'sınav ID={exam.id}, aktif atama hazırlanan={assignments_reset}, '
                f'parola={raw_password}'
            )
        )
