from django.test import TestCase
from rest_framework.test import APIClient

from .models import CustomUser


class AuthenticatedProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_profile_restores_student_identity_and_current_data(self):
        student = CustomUser.objects.create_user(
            username='profile-student',
            password='test-pass',
            user_type='STUDENT',
            first_name='Student',
            last_name='User',
        )
        student.student_profile.language = 'İngilizce'
        student.student_profile.level = 'B1'
        student.student_profile.save(update_fields=['language', 'level'])
        self.client.force_authenticate(student)

        response = self.client.get('/api/accounts/profile/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['user_type'], 'STUDENT')
        self.assertEqual(response.data['language'], 'İngilizce')
        self.assertEqual(response.data['tahminiSeviye'], 'B1')
        self.assertIn('no-store', response['Cache-Control'])

    def test_profile_restores_instructor_department(self):
        instructor = CustomUser.objects.create_user(
            username='profile-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        instructor.instructor_profile.department = 'almanca'
        instructor.instructor_profile.save(update_fields=['department'])
        self.client.force_authenticate(instructor)

        response = self.client.get('/api/accounts/profile/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['user_type'], 'INSTRUCTOR')
        self.assertEqual(response.data['user']['department'], 'almanca')
        self.assertEqual(response.data['department'], 'almanca')

    def test_profile_restores_admin_identity_without_student_profile(self):
        admin = CustomUser.objects.create_user(
            username='profile-admin',
            password='test-pass',
            user_type='ADMIN',
        )
        self.client.force_authenticate(admin)

        response = self.client.get('/api/accounts/profile/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user']['user_type'], 'ADMIN')
