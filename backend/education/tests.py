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

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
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
        self.assertIn('/media/', response.data[0]['file_url'])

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
        self.assertEqual(other_department.status_code, status.HTTP_400_BAD_REQUEST)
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
