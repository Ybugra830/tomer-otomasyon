from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CustomUser
from analytics.models import ExperimentEventLog


class ExperimentEventLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='analytics-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.instructor = CustomUser.objects.create_user(
            username='analytics-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
        )
        cls.student = CustomUser.objects.create_user(
            username='analytics-student',
            password='student-password',
            user_type='STUDENT',
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_permissions_for_event_endpoints(self):
        self.assertEqual(
            self.client.post('/api/analytics/events/', {'action_type': 'TASK_START'}, format='json').status_code,
            401,
        )
        self.assertEqual(self.client.get('/api/analytics/admin/events/').status_code, 401)

        for non_admin in (self.student, self.instructor):
            with self.subTest(user_type=non_admin.user_type):
                self.client.force_authenticate(non_admin)
                self.assertEqual(self.client.get('/api/analytics/admin/events/').status_code, 403)
                create_resp = self.client.post(
                    '/api/analytics/events/',
                    {
                        'participant_code': 'P001',
                        'task_code': 'G1',
                        'condition': 'B',
                        'task_set': 'Set 1',
                        'action_type': 'TASK_COMPLETE',
                        'duration_seconds': 42.5,
                        'is_success': True,
                    },
                    format='json',
                )
                self.assertEqual(create_resp.status_code, 201)

    def test_300_second_cap_and_technical_interruption_rules(self):
        self.client.force_authenticate(self.student)
        now = timezone.now()

        # 1. Süresi içinde doğru tamamlanan görev -> gerçek süre (45 sn)
        ok_resp = self.client.post(
            '/api/analytics/events/',
            {
                'participant_code': 'P001',
                'task_code': 'G1',
                'condition': 'B',
                'task_set': 'Set 1',
                'action_type': 'G1_SUBMIT',
                'started_at': (now - timedelta(seconds=45)).isoformat(),
                'finished_at': now.isoformat(),
                'is_success': True,
            },
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 201)
        self.assertAlmostEqual(ok_resp.data['duration_seconds'], 45.0, delta=0.5)
        self.assertTrue(ok_resp.data['is_success'])

        # 2. 300 sn aşan görev -> 300 sn ceza + is_success=False + TIMEOUT_EXCEEDED
        timeout_resp = self.client.post(
            '/api/analytics/events/',
            {
                'participant_code': 'P001',
                'task_code': 'G2',
                'condition': 'A',
                'task_set': 'Set 1',
                'action_type': 'G2_SUBMIT',
                'started_at': (now - timedelta(seconds=420)).isoformat(),
                'finished_at': now.isoformat(),
                'is_success': True,
            },
            format='json',
        )
        self.assertEqual(timeout_resp.status_code, 201)
        self.assertEqual(timeout_resp.data['duration_seconds'], 300.0)
        self.assertFalse(timeout_resp.data['is_success'])
        self.assertEqual(timeout_resp.data['error_type'], 'TIMEOUT_EXCEEDED')

        # 3. Yanlış tamamlanan görev -> 300 sn ceza
        failed_resp = self.client.post(
            '/api/analytics/events/',
            {
                'participant_code': 'P002',
                'task_code': 'G3',
                'condition': 'B',
                'task_set': 'Set 2',
                'action_type': 'G3_ACCESS',
                'duration_seconds': 55.0,
                'is_success': False,
                'error_type': 'VALIDATION_ERROR',
            },
            format='json',
        )
        self.assertEqual(failed_resp.status_code, 201)
        self.assertEqual(failed_resp.data['duration_seconds'], 300.0)
        self.assertFalse(failed_resp.data['is_success'])

        # 4. Teknik kesinti -> kullanıcı hatasından ayrıştırılır
        tech_resp = self.client.post(
            '/api/analytics/events/',
            {
                'participant_code': 'P002',
                'task_code': 'G2',
                'condition': 'B',
                'task_set': 'Set 2',
                'action_type': 'TECHNICAL_INTERRUPTION',
                'duration_seconds': 75.0,
                'is_success': False,
                'error_type': 'NETWORK_DROP',
                'is_technical_interruption': True,
            },
            format='json',
        )
        self.assertEqual(tech_resp.status_code, 201)
        self.assertTrue(tech_resp.data['is_technical_interruption'])
        self.assertEqual(tech_resp.data['duration_seconds'], 75.0)

        # Admin sayfalı ve filtreli liste doğrulaması
        self.client.force_authenticate(self.admin)
        admin_list = self.client.get('/api/analytics/admin/events/?is_technical_interruption=true')
        self.assertEqual(admin_list.status_code, 200)
        self.assertEqual(admin_list.data['count'], 1)
        self.assertEqual(admin_list.data['results'][0]['error_type'], 'NETWORK_DROP')
        self.assertEqual(ExperimentEventLog.objects.count(), 4)
