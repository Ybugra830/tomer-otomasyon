import shutil
import tempfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from .models import InstructorTask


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
