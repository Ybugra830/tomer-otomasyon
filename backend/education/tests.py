import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from exams.models import StudentLevelEvaluation
from .models import InstructorTask, StudentCertificate


class InstructorTaskApiTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.settings_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.instructor = CustomUser.objects.create_user(
            username='instructor', password='test', user_type='INSTRUCTOR',
            first_name='Ayşe', last_name='Hoca',
        )
        self.instructor.instructor_profile.department = 'ingilizce'
        self.instructor.instructor_profile.save(update_fields=['department'])

        self.student = CustomUser.objects.create_user(
            username='student', password='test', user_type='STUDENT',
            first_name='Ali', last_name='Öğrenci',
        )
        self.student.student_profile.language = 'İngilizce'
        self.student.student_profile.save(update_fields=['language'])

        self.other_student = CustomUser.objects.create_user(
            username='other-student', password='test', user_type='STUDENT',
        )
        self.other_student.student_profile.language = 'Almanca'
        self.other_student.student_profile.save(update_fields=['language'])

        self.upload_url = '/api/education/instructor/upload/'
        self.tasks_url = '/api/education/student/tasks/'

    def _task_payload(self, student=None, file_name='lesson.pdf', content=b'%PDF-test'):
        return {
            'title': 'Dinleme Çalışması',
            'target': 'individual',
            'student_id': (student or self.student).id,
            'materialType': 'dinleme',
            'message': 'Dosyayı dinleyip not alın.',
            'file': SimpleUploadedFile(file_name, content),
        }

    def test_instructor_can_upload_supported_task_files(self):
        self.client.force_authenticate(self.instructor)

        for file_name, content in [('lesson.pdf', b'%PDF-test'), ('audio.mp3', b'ID3-test')]:
            with self.subTest(file_name=file_name):
                response = self.client.post(
                    self.upload_url,
                    self._task_payload(file_name=file_name, content=content),
                    format='multipart',
                )

                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                task = InstructorTask.objects.get(pk=response.data['id'])
                self.assertEqual(task.student, self.student)
                self.assertEqual(task.instructor, self.instructor)
                self.assertEqual(task.message, 'Dosyayı dinleyip not alın.')
                self.assertTrue(task.file.name.endswith(file_name))

    def test_upload_rejects_unsupported_and_oversized_files(self):
        self.client.force_authenticate(self.instructor)

        unsupported = self.client.post(
            self.upload_url,
            self._task_payload(file_name='unsafe.exe'),
            format='multipart',
        )
        self.assertEqual(unsupported.status_code, status.HTTP_400_BAD_REQUEST)

        with patch('education.views.MAX_TASK_FILE_SIZE', 1):
            oversized = self.client.post(
                self.upload_url,
                self._task_payload(file_name='large.pdf', content=b'12'),
                format='multipart',
            )
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(InstructorTask.objects.count(), 0)

    def test_instructor_cannot_assign_task_outside_department(self):
        self.client.force_authenticate(self.instructor)
        response = self.client.post(
            self.upload_url,
            self._task_payload(student=self.other_student),
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(InstructorTask.objects.count(), 0)

    def test_student_only_sees_own_incomplete_tasks(self):
        visible = InstructorTask.objects.create(
            instructor=self.instructor, student=self.student, title='Aktif', task_type='okuma',
            file=SimpleUploadedFile('reading.pdf', b'%PDF'),
        )
        InstructorTask.objects.create(
            instructor=self.instructor, student=self.student, title='Bitti',
            task_type='gramer', is_completed=True,
        )
        InstructorTask.objects.create(
            instructor=self.instructor, student=self.other_student, title='Başkasının',
            task_type='dinleme',
        )
        self.client.force_authenticate(self.student)

        response = self.client.get(self.tasks_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row['id'] for row in response.data], [visible.id])
        self.assertEqual(response.data[0]['file_name'], 'reading.pdf')
        self.assertEqual(response.data[0]['file_kind'], 'pdf')
        self.assertIn(f'/api/education/tasks/{visible.id}/download/', response.data[0]['file_url'])
        self.assertNotIn('/media/', response.data[0]['file_url'])

    def test_legacy_task_without_file_is_returned_safely(self):
        task = InstructorTask.objects.create(
            instructor=self.instructor, student=self.student, title='Dosyasız', task_type='genel',
        )
        self.client.force_authenticate(self.student)

        response = self.client.get(self.tasks_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]['id'], task.id)
        self.assertIsNone(response.data[0]['file_url'])
        self.assertIsNone(response.data[0]['file_name'])
        self.assertIsNone(response.data[0]['file_kind'])

    def test_completed_task_disappears_after_patch(self):
        task = InstructorTask.objects.create(
            instructor=self.instructor, student=self.student, title='Tamamla', task_type='okuma',
        )
        self.client.force_authenticate(self.student)

        patch_response = self.client.patch(
            self.tasks_url, {'task_id': task.id, 'is_completed': True}, format='json',
        )
        list_response = self.client.get(self.tasks_url)

        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data, [])

    def test_tasks_endpoint_permissions(self):
        anonymous = self.client.get(self.tasks_url)
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(self.instructor)
        forbidden = self.client.get(self.tasks_url)
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)


class StudentCertificateApiTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.settings_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.instructor = CustomUser.objects.create_user(
            username='certificate-instructor', password='test', user_type='INSTRUCTOR',
            first_name='Seda', last_name='Hoca',
        )
        self.instructor.instructor_profile.department = 'ingilizce'
        self.instructor.instructor_profile.save(update_fields=['department'])

        self.student = CustomUser.objects.create_user(
            username='certificate-student', password='test', user_type='STUDENT',
            first_name='Deniz', last_name='Öğrenci',
        )
        self.student.student_profile.language = 'İngilizce'
        self.student.student_profile.level = 'B1'
        self.student.student_profile.save(update_fields=['language', 'level'])

        self.other_student = CustomUser.objects.create_user(
            username='certificate-other', password='test', user_type='STUDENT',
        )
        self.other_student.student_profile.language = 'Almanca'
        self.other_student.student_profile.level = 'B1'
        self.other_student.student_profile.save(update_fields=['language', 'level'])

        StudentLevelEvaluation.objects.create(
            student=self.student,
            instructor=self.instructor,
            evaluated_level='B1',
            average_score=85,
            is_passed=True,
            assigned_new_level='B1',
        )

        self.assign_url = '/api/education/instructor/assign-certificate/'
        self.list_url = '/api/education/student/certificates/'

    def _pdf(self, name='certificate.pdf', content=b'%PDF-1.4 certificate'):
        return SimpleUploadedFile(name, content, content_type='application/pdf')

    def _payload(self, level='B1', student=None, uploaded_file=None):
        return {
            'student_id': (student or self.student).id,
            'level': level,
            'certificate_file': uploaded_file or self._pdf(),
        }

    def test_create_and_replace_certificate_for_same_level(self):
        self.client.force_authenticate(self.instructor)
        first = self.client.post(self.assign_url, self._payload(), format='multipart')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        certificate = StudentCertificate.objects.get(student=self.student, level='B1')
        old_file_name = certificate.certificate_file.name

        with self.captureOnCommitCallbacks(execute=True):
            second = self.client.post(
                self.assign_url,
                self._payload(uploaded_file=self._pdf('replacement.pdf', b'%PDF-1.7 replacement')),
                format='multipart',
            )

        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertFalse(second.data['created'])
        self.assertEqual(StudentCertificate.objects.filter(student=self.student, level='B1').count(), 1)
        certificate.refresh_from_db()
        self.assertNotEqual(certificate.certificate_file.name, old_file_name)
        self.assertFalse(certificate.certificate_file.storage.exists(old_file_name))

    def test_rejects_invalid_pdf_and_oversized_file(self):
        self.client.force_authenticate(self.instructor)

        wrong_extension = self.client.post(
            self.assign_url,
            self._payload(uploaded_file=SimpleUploadedFile('certificate.txt', b'%PDF-1.4', content_type='application/pdf')),
            format='multipart',
        )
        invalid_signature = self.client.post(
            self.assign_url,
            self._payload(uploaded_file=SimpleUploadedFile('certificate.pdf', b'not-a-pdf', content_type='application/pdf')),
            format='multipart',
        )
        with patch('education.views.MAX_CERTIFICATE_FILE_SIZE', 1):
            oversized = self.client.post(
                self.assign_url,
                self._payload(uploaded_file=self._pdf(content=b'%PDF-1.4')),
                format='multipart',
            )

        self.assertEqual(wrong_extension.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(invalid_signature.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(StudentCertificate.objects.exists())

    def test_rejects_unconfirmed_above_level_and_other_department(self):
        self.client.force_authenticate(self.instructor)

        above_level = self.client.post(self.assign_url, self._payload(level='B2'), format='multipart')
        other_department = self.client.post(
            self.assign_url,
            self._payload(student=self.other_student),
            format='multipart',
        )

        unconfirmed = CustomUser.objects.create_user(
            username='unconfirmed-certificate', password='test', user_type='STUDENT',
        )
        unconfirmed.student_profile.language = 'İngilizce'
        unconfirmed.student_profile.level = 'A2'
        unconfirmed.student_profile.save(update_fields=['language', 'level'])
        no_confirmed_level = self.client.post(
            self.assign_url,
            self._payload(level='A1', student=unconfirmed),
            format='multipart',
        )

        self.assertEqual(above_level.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(other_department.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(no_confirmed_level.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(StudentCertificate.objects.exists())

    def test_student_lists_and_downloads_only_own_certificates(self):
        older = StudentCertificate.objects.create(
            student=self.student,
            instructor=self.instructor,
            level='A1',
            certificate_file=self._pdf('a1.pdf'),
            created_at=timezone.now() - timedelta(days=2),
        )
        newer = StudentCertificate.objects.create(
            student=self.student,
            instructor=self.instructor,
            level='B1',
            certificate_file=self._pdf('b1.pdf'),
            created_at=timezone.now(),
        )
        other = StudentCertificate.objects.create(
            student=self.other_student,
            instructor=self.instructor,
            level='A1',
            certificate_file=self._pdf('other.pdf'),
        )
        self.client.force_authenticate(self.student)

        listing = self.client.get(self.list_url)
        own_download = self.client.get(f'/api/education/student/certificates/{newer.id}/download/')
        other_download = self.client.get(f'/api/education/student/certificates/{other.id}/download/')

        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in listing.data], [newer.id, older.id])
        self.assertNotIn('certificate_file', listing.data[0])
        self.assertIn(f'/{newer.id}/download/', listing.data[0]['download_url'])
        self.assertEqual(own_download.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(own_download.streaming_content).startswith(b'%PDF-'))
        self.assertEqual(other_download.status_code, status.HTTP_404_NOT_FOUND)

    def test_certificate_endpoint_permissions(self):
        anonymous_list = self.client.get(self.list_url)
        anonymous_assign = self.client.post(self.assign_url, self._payload(), format='multipart')
        self.assertEqual(anonymous_list.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(anonymous_assign.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(self.instructor)
        instructor_list = self.client.get(self.list_url)
        self.assertEqual(instructor_list.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(self.student)
        student_assign = self.client.post(self.assign_url, self._payload(), format='multipart')
        self.assertEqual(student_assign.status_code, status.HTTP_403_FORBIDDEN)


class Phase3EducationPerformanceAndEventLogTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.settings_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        from .models import CourseMaterial, MaterialCategory

        self.instructor = CustomUser.objects.create_user(
            username='p3-edu-instructor',
            password='test',
            user_type='INSTRUCTOR',
            first_name='Merve',
            last_name='Hoca',
        )
        self.instructor.instructor_profile.department = 'ingilizce'
        self.instructor.instructor_profile.save(update_fields=['department'])

        self.students = []
        for idx in range(5):
            student = CustomUser.objects.create_user(
                username=f'p3-edu-student-{idx}',
                password='test',
                user_type='STUDENT',
                first_name=f'Öğrenci{idx}',
                last_name='Test',
            )
            student.student_profile.language = 'İngilizce'
            student.student_profile.level = 'B1'
            student.student_profile.save(update_fields=['language', 'level'])
            self.students.append(student)

        self.student = self.students[0]
        StudentLevelEvaluation.objects.create(
            student=self.student,
            instructor=self.instructor,
            evaluated_level='B1',
            average_score=82,
            is_passed=True,
            assigned_new_level='B1',
        )

        self.category = MaterialCategory.objects.create(name='Gramer', icon_type='pdf')
        for idx in range(5):
            CourseMaterial.objects.create(
                title=f'Materyal {idx}',
                category=self.category,
                language='ingilizce',
                level='B1',
                file=SimpleUploadedFile(f'mat_{idx}.pdf', b'%PDF-1.4 content'),
                file_size='0.1 MB',
                uploaded_by=self.instructor,
            )
            InstructorTask.objects.create(
                instructor=self.instructor,
                student=self.students[idx],
                title=f'Görev {idx}',
                task_type='okuma',
                file=SimpleUploadedFile(f'task_{idx}.pdf', b'%PDF-1.4 task'),
            )
            StudentCertificate.objects.create(
                student=self.student,
                instructor=self.instructor,
                level=['A1', 'A2', 'B1', 'B2', 'C1'][idx],
                certificate_file=SimpleUploadedFile(
                    f'cert_{idx}.pdf',
                    b'%PDF-1.4 cert',
                    content_type='application/pdf',
                ),
            )

    def test_instructor_archive_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.instructor)
        with self.assertNumQueries(2):
            response = self.client.get('/api/education/instructor/archive/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 10)

    def test_instructor_student_list_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.instructor)
        with self.assertNumQueries(1):
            response = self.client.get('/api/education/instructor/students/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 5)

    def test_student_certificates_list_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.student)
        with self.assertNumQueries(1):
            response = self.client.get('/api/education/student/certificates/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 5)

    def test_course_materials_access_logs_g3_event_and_has_constant_queries(self):
        from analytics.models import ExperimentEventLog

        self.client.force_authenticate(self.student)
        # 1: student_profile, 2: MaterialCategory, 3: CourseMaterial, 4-6: SAVEPOINT + ExperimentEventLog INSERT + RELEASE
        with self.assertNumQueries(6):
            response = self.client.get('/api/education/materials/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['Gramer']), 5)
        log = ExperimentEventLog.objects.filter(
            task_code='G3',
            action_type='MATERIAL_ACCESS',
            actor=self.student,
        ).first()
        self.assertIsNotNone(log)
        self.assertTrue(log.is_success)
        self.assertEqual(log.metadata.get('material_count'), 5)

    def test_certificate_assign_logs_g3_event(self):
        from analytics.models import ExperimentEventLog

        self.client.force_authenticate(self.instructor)
        response = self.client.post(
            '/api/education/instructor/assign-certificate/',
            {
                'student_id': self.student.id,
                'level': 'B1',
                'certificate_file': SimpleUploadedFile(
                    'b1_cert.pdf',
                    b'%PDF-1.4 cert',
                    content_type='application/pdf',
                ),
            },
            format='multipart',
        )
        self.assertIn(response.status_code, (status.HTTP_200_OK, status.HTTP_201_CREATED))
        log = ExperimentEventLog.objects.filter(
            task_code='G3',
            action_type='CERTIFICATE_ASSIGN',
            actor=self.instructor,
        ).first()
        self.assertIsNotNone(log)
        self.assertTrue(log.is_success)
        self.assertEqual(log.metadata.get('level'), 'B1')

    def test_student_cannot_complete_other_student_task_and_cannot_see_other_language_materials(self):
        from education.models import CourseMaterial

        other_student = CustomUser.objects.create_user(
            username='edu-idor-other-student',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        other_student.student_profile.language = 'ingilizce'
        other_student.student_profile.level = 'A1'
        other_student.student_profile.is_approved = True
        other_student.student_profile.approval_status = 'ONAYLANDI'
        other_student.student_profile.save()

        other_task = InstructorTask.objects.create(
            instructor=self.instructor,
            student=other_student,
            title='Başka Öğrencinin Görevi',
            task_type='Gramer',
            is_completed=False,
        )
        CourseMaterial.objects.create(
            title='Almanca İzole Materyal',
            category=self.category,
            language='almanca',
            level='A1',
            file=SimpleUploadedFile('de.pdf', b'%PDF-1.4 de', content_type='application/pdf'),
        )

        # 1. Öğrenci başka öğrencinin görevini PATCH ile tamamlayamaz
        self.client.force_authenticate(self.student)
        patch_resp = self.client.patch(
            '/api/education/student/tasks/',
            {'task_id': other_task.id, 'is_completed': True},
            format='json',
        )
        self.assertIn(patch_resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
        other_task.refresh_from_db()
        self.assertFalse(other_task.is_completed)

        # 2. İngilizce öğrencisi Almanca materyali göremez
        mat_resp = self.client.get('/api/education/materials/')
        self.assertEqual(mat_resp.status_code, status.HTTP_200_OK)
        all_titles = [
            item['title']
            for items in mat_resp.data.values()
            for item in items
        ]
        self.assertNotIn('Almanca İzole Materyal', all_titles)


class P0EducationSecurityAndLevelGateTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.settings_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        from .models import CourseMaterial, MaterialCategory

        self.instructor_en = CustomUser.objects.create_user(
            username='p0-edu-inst-en',
            password='Password123!',
            user_type='INSTRUCTOR',
        )
        self.instructor_en.instructor_profile.department = 'ingilizce'
        self.instructor_en.instructor_profile.save(update_fields=['department'])

        self.instructor_de = CustomUser.objects.create_user(
            username='p0-edu-inst-de',
            password='Password123!',
            user_type='INSTRUCTOR',
        )
        self.instructor_de.instructor_profile.department = 'almanca'
        self.instructor_de.instructor_profile.save(update_fields=['department'])

        self.unconfirmed_student = CustomUser.objects.create_user(
            username='p0-edu-unconfirmed',
            password='Password123!',
            user_type='STUDENT',
        )
        self.unconfirmed_student.student_profile.language = 'İngilizce'
        self.unconfirmed_student.student_profile.level = 'B1'
        self.unconfirmed_student.student_profile.save(update_fields=['language', 'level'])

        self.b1_student = CustomUser.objects.create_user(
            username='p0-edu-b1',
            password='Password123!',
            user_type='STUDENT',
        )
        self.b1_student.student_profile.language = 'İngilizce'
        self.b1_student.student_profile.level = 'B1'
        self.b1_student.student_profile.confirmed_level = 'B1'
        self.b1_student.student_profile.save(update_fields=['language', 'level', 'confirmed_level'])

        self.category = MaterialCategory.objects.create(name='Gramer', icon_type='pdf')
        self.mat_a1 = CourseMaterial.objects.create(
            title='A1 English PDF',
            category=self.category,
            language='ingilizce',
            level='A1',
            file=SimpleUploadedFile('a1.pdf', b'%PDF-1.4 a1'),
            uploaded_by=self.instructor_en,
        )
        self.mat_b1 = CourseMaterial.objects.create(
            title='B1 English PDF',
            category=self.category,
            language='ingilizce',
            level='B1',
            file=SimpleUploadedFile('b1.pdf', b'%PDF-1.4 b1'),
            uploaded_by=self.instructor_en,
        )
        self.mat_c1 = CourseMaterial.objects.create(
            title='C1 English PDF',
            category=self.category,
            language='ingilizce',
            level='C1',
            file=SimpleUploadedFile('c1.pdf', b'%PDF-1.4 c1'),
            uploaded_by=self.instructor_en,
        )
        self.mat_de = CourseMaterial.objects.create(
            title='B1 German PDF',
            category=self.category,
            language='almanca',
            level='B1',
            file=SimpleUploadedFile('de.pdf', b'%PDF-1.4 de'),
            uploaded_by=self.instructor_de,
        )

    def test_materials_require_confirmed_level_and_enforce_cumulative_level_gate(self):
        self.client.force_authenticate(self.unconfirmed_student)
        unconfirmed_resp = self.client.get('/api/education/materials/')
        self.assertEqual(unconfirmed_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(unconfirmed_resp.data, {})

        a1_student = CustomUser.objects.create_user(
            username='p0-edu-a1',
            password='Password123!',
            user_type='STUDENT',
        )
        a1_student.student_profile.language = 'İngilizce'
        a1_student.student_profile.level = 'A1'
        a1_student.student_profile.confirmed_level = 'A1'
        a1_student.student_profile.save(update_fields=['language', 'level', 'confirmed_level'])

        c2_student = CustomUser.objects.create_user(
            username='p0-edu-c2',
            password='Password123!',
            user_type='STUDENT',
        )
        c2_student.student_profile.language = 'İngilizce'
        c2_student.student_profile.level = 'C2'
        c2_student.student_profile.confirmed_level = 'C2'
        c2_student.student_profile.save(update_fields=['language', 'level', 'confirmed_level'])

        self.client.force_authenticate(a1_student)
        a1_resp = self.client.get('/api/education/materials/')
        self.assertEqual(a1_resp.status_code, status.HTTP_200_OK)
        self.assertEqual([item['title'] for item in a1_resp.data.get('Gramer', [])], ['A1 English PDF'])
        self.assertEqual(self.client.get(f'/api/education/materials/{self.mat_b1.id}/download/').status_code, 403)

        self.client.force_authenticate(self.b1_student)
        b1_resp = self.client.get('/api/education/materials/')
        self.assertEqual(b1_resp.status_code, status.HTTP_200_OK)
        titles = {item['title'] for item in b1_resp.data.get('Gramer', [])}
        self.assertEqual(titles, {'A1 English PDF', 'B1 English PDF'})
        self.assertEqual(self.client.get(f'/api/education/materials/{self.mat_c1.id}/download/').status_code, 403)

        self.client.force_authenticate(c2_student)
        c2_resp = self.client.get('/api/education/materials/')
        self.assertEqual(c2_resp.status_code, status.HTTP_200_OK)
        c2_titles = {item['title'] for item in c2_resp.data.get('Gramer', [])}
        self.assertEqual(c2_titles, {'A1 English PDF', 'B1 English PDF', 'C1 English PDF'})
        self.assertEqual(self.client.get(f'/api/education/materials/{self.mat_b1.id}/download/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/education/materials/{self.mat_de.id}/download/').status_code, 403)

    def test_student_note_enforces_material_access_and_rejects_bad_material_id(self):
        self.client.force_authenticate(self.b1_student)
        self.assertEqual(self.client.get('/api/education/notes/?material_id=abc').status_code, 400)
        self.assertEqual(self.client.get(f'/api/education/notes/?material_id={self.mat_c1.id}').status_code, 403)
        self.assertEqual(
            self.client.post('/api/education/notes/', {'material_id': self.mat_de.id, 'note_text': 'hack'}, format='json').status_code,
            403,
        )
        ok = self.client.post(
            '/api/education/notes/',
            {'material_id': self.mat_b1.id, 'note_text': 'my b1 note'},
            format='json',
        )
        self.assertEqual(ok.status_code, 200)

    def test_all_class_upload_validates_files_and_individual_does_not_create_category(self):
        from .models import CourseMaterial, MaterialCategory

        initial_categories = MaterialCategory.objects.count()
        self.client.force_authenticate(self.instructor_en)

        bad_ext = self.client.post(
            '/api/education/instructor/upload/',
            {
                'title': 'Malicious HTML',
                'target': 'all_class',
                'materialType': 'OzelKategori',
                'level': 'B1',
                'file': SimpleUploadedFile('xss.html', b'<script>alert(1)</script>'),
            },
            format='multipart',
        )
        self.assertEqual(bad_ext.status_code, 400)
        self.assertEqual(CourseMaterial.objects.filter(title='Malicious HTML').count(), 0)

        task_resp = self.client.post(
            '/api/education/instructor/upload/',
            {
                'title': 'Bireysel Görev',
                'target': 'individual',
                'student_id': self.b1_student.id,
                'materialType': 'BireyselKategori',
                'file': SimpleUploadedFile('task.pdf', b'%PDF-1.4 task'),
            },
            format='multipart',
        )
        self.assertEqual(task_resp.status_code, 201)
        self.assertEqual(MaterialCategory.objects.count(), initial_categories)

    def test_live_class_rejects_javascript_scheme_and_accepts_https(self):
        self.client.force_authenticate(self.instructor_en)
        bad_resp = self.client.post(
            '/api/education/instructor/live-class/',
            {'meet_link': 'javascript:alert(1)'},
            format='json',
        )
        self.assertEqual(bad_resp.status_code, 400)

        ok_resp = self.client.post(
            '/api/education/instructor/live-class/',
            {'meet_link': 'https://meet.google.com/abc-defg-hij'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 201)

    def test_task_patch_false_string_does_not_mark_completed(self):
        task = InstructorTask.objects.create(
            instructor=self.instructor_en,
            student=self.b1_student,
            title='Keep Open',
            task_type='okuma',
            is_completed=False,
        )
        self.client.force_authenticate(self.b1_student)
        resp = self.client.patch(
            '/api/education/student/tasks/',
            {'task_id': task.id, 'is_completed': 'false'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        task.refresh_from_db()
        self.assertFalse(task.is_completed)

    def test_authenticated_material_and_task_download_permissions(self):
        task = InstructorTask.objects.create(
            instructor=self.instructor_en,
            student=self.b1_student,
            title='Private Task',
            task_type='okuma',
            file=SimpleUploadedFile('private_task.pdf', b'%PDF-1.4 private-task'),
        )
        mat_url = f'/api/education/materials/{self.mat_b1.id}/download/'
        task_url = f'/api/education/tasks/{task.id}/download/'

        self.assertEqual(self.client.get(mat_url).status_code, 401)
        self.assertEqual(self.client.get(task_url).status_code, 401)

        self.client.force_authenticate(self.unconfirmed_student)
        self.assertEqual(self.client.get(mat_url).status_code, 403)
        self.assertEqual(self.client.get(task_url).status_code, 403)

        self.client.force_authenticate(self.instructor_de)
        self.assertEqual(self.client.get(mat_url).status_code, 403)
        self.assertEqual(self.client.get(task_url).status_code, 403)

        self.client.force_authenticate(self.b1_student)
        ok_mat = self.client.get(mat_url)
        ok_task = self.client.get(task_url)
        self.assertEqual(ok_mat.status_code, 200)
        self.assertTrue(b''.join(ok_mat.streaming_content).startswith(b'%PDF-1.4 b1'))
        self.assertEqual(ok_task.status_code, 200)
        self.assertTrue(b''.join(ok_task.streaming_content).startswith(b'%PDF-1.4 private-task'))

    def test_direct_media_url_returns_404_even_with_debug_true_and_serializers_use_protected_urls(self):
        from django.test import override_settings

        with override_settings(DEBUG=True):
            self.assertEqual(self.client.get(self.mat_b1.file.url).status_code, 404)

        self.client.force_authenticate(self.b1_student)
        mat_list = self.client.get('/api/education/materials/').data
        b1_items = [item for items in mat_list.values() for item in items]
        self.assertTrue(b1_items)
        for item in b1_items:
            self.assertIn(f"/api/education/materials/{item['id']}/download/", item['file_url'])
            self.assertNotIn('/media/', item['file_url'])

    def test_item_11_dynamic_live_class_status_is_branch_scoped_and_toggles(self):
        # 1. Başlangıçta aktif yayın yok -> is_active=False
        self.client.force_authenticate(self.b1_student)
        initial = self.client.get('/api/education/student/live-class/')
        self.assertEqual(initial.status_code, 200)
        self.assertFalse(initial.data['is_active'])

        # 2. Farklı branştaki (Almanca) eğitmen canlı yayın açarsa İngilizce öğrencide hala False
        self.client.force_authenticate(self.instructor_de)
        de_start = self.client.post(
            '/api/education/instructor/live-class/',
            {'meet_link': 'https://meet.google.com/de-live-room'},
            format='json',
        )
        self.assertEqual(de_start.status_code, 201)

        self.client.force_authenticate(self.b1_student)
        other_branch = self.client.get('/api/education/student/live-class/')
        self.assertEqual(other_branch.status_code, 200)
        self.assertFalse(other_branch.data['is_active'])

        # 3. Öğrencinin kendi branşındaki (İngilizce) eğitmen yayın açarsa True
        self.client.force_authenticate(self.instructor_en)
        en_start = self.client.post(
            '/api/education/instructor/live-class/',
            {'meet_link': 'https://meet.google.com/en-live-room'},
            format='json',
        )
        self.assertEqual(en_start.status_code, 201)

        self.client.force_authenticate(self.b1_student)
        active_resp = self.client.get('/api/education/student/live-class/')
        self.assertEqual(active_resp.status_code, 200)
        self.assertTrue(active_resp.data['is_active'])
        self.assertEqual(active_resp.data['meet_link'], 'https://meet.google.com/en-live-room')

        # 4. Eğitmen yayını sonlandırınca tekrar False
        self.client.force_authenticate(self.instructor_en)
        end_resp = self.client.patch('/api/education/instructor/live-class/', {}, format='json')
        self.assertEqual(end_resp.status_code, 200)

        self.client.force_authenticate(self.b1_student)
        after_end = self.client.get('/api/education/student/live-class/')
        self.assertEqual(after_end.status_code, 200)
        self.assertFalse(after_end.data['is_active'])

    def test_p2_instructor_can_delete_own_material_and_task_with_ownership_enforcement(self):
        import os
        from .models import CourseMaterial

        task = InstructorTask.objects.create(
            instructor=self.instructor_en,
            student=self.b1_student,
            title='Silinecek Görev',
            task_type='okuma',
            file=SimpleUploadedFile('del_task.pdf', b'%PDF-1.4 del-task'),
        )
        mat_path = self.mat_a1.file.path
        task_path = task.file.path
        self.assertTrue(os.path.exists(mat_path))
        self.assertTrue(os.path.exists(task_path))

        # Öğrenci silemez (403)
        self.client.force_authenticate(self.b1_student)
        self.assertEqual(self.client.delete(f'/api/education/instructor/materials/{self.mat_a1.id}/').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/education/instructor/tasks/{task.id}/').status_code, 403)

        # Başka eğitmen silemez (403)
        self.client.force_authenticate(self.instructor_de)
        self.assertEqual(self.client.delete(f'/api/education/instructor/materials/{self.mat_a1.id}/').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/education/instructor/tasks/{task.id}/').status_code, 403)

        # Arşiv öğelerinde raw_id ve kind alanları döner
        self.client.force_authenticate(self.instructor_en)
        archive_resp = self.client.get('/api/education/instructor/archive/')
        self.assertEqual(archive_resp.status_code, 200)
        mat_entry = next(item for item in archive_resp.data if item['id'] == f'mat_{self.mat_a1.id}')
        self.assertEqual(mat_entry['raw_id'], self.mat_a1.id)
        self.assertEqual(mat_entry['kind'], 'material')

        # Kendi materyalini ve görevini silebilir (204) ve fiziksel dosyalar commit sonrası silinir
        with self.captureOnCommitCallbacks(execute=True):
            del_mat = self.client.delete(f'/api/education/instructor/materials/{self.mat_a1.id}/')
            del_task = self.client.delete(f'/api/education/instructor/tasks/{task.id}/')
        self.assertEqual(del_mat.status_code, 204)
        self.assertEqual(del_task.status_code, 204)
        self.assertFalse(CourseMaterial.objects.filter(id=self.mat_a1.id).exists())
        self.assertFalse(InstructorTask.objects.filter(id=task.id).exists())
        self.assertFalse(os.path.exists(mat_path))
        self.assertFalse(os.path.exists(task_path))

    def test_wav_all_class_material_resolves_audio_type_and_level_access(self):
        c2_student = CustomUser.objects.create_user(
            username='p0-edu-wav-c2',
            password='Password123!',
            user_type='STUDENT',
        )
        c2_student.student_profile.language = 'İngilizce'
        c2_student.student_profile.level = 'C2'
        c2_student.student_profile.confirmed_level = 'C2'
        c2_student.student_profile.save(update_fields=['language', 'level', 'confirmed_level'])

        self.client.force_authenticate(self.instructor_en)
        wav_bytes = b'RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00'
        upload_resp = self.client.post(
            '/api/education/instructor/upload/',
            {
                'title': 'B1 Listening Sample WAV',
                'type': 'Dinleme Materyalleri',
                'target': 'all_class',
                'level': 'B1',
                'file': SimpleUploadedFile('sample.wav', wav_bytes, content_type='audio/wav'),
            },
            format='multipart',
        )
        self.assertEqual(upload_resp.status_code, status.HTTP_200_OK)
        mat_id = upload_resp.data['id']

        # B1 and C2 students see and download it (200) with material_type='audio'
        for allowed_student in (self.b1_student, c2_student):
            self.client.force_authenticate(allowed_student)
            list_resp = self.client.get('/api/education/materials/')
            self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
            audio_items = list_resp.data.get('Dinleme Materyalleri', [])
            matched = [item for item in audio_items if item['id'] == mat_id]
            self.assertEqual(len(matched), 1)
            self.assertEqual(matched[0]['material_type'], 'audio')
            self.assertEqual(matched[0]['level'], 'B1')
            dl_resp = self.client.get(f'/api/education/materials/{mat_id}/download/')
            self.assertEqual(dl_resp.status_code, status.HTTP_200_OK)

        # Unconfirmed student cannot see or download it (403)
        self.client.force_authenticate(self.unconfirmed_student)
        self.assertEqual(self.client.get(f'/api/education/materials/{mat_id}/download/').status_code, status.HTTP_403_FORBIDDEN)



