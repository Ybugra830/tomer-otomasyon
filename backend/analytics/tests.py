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

    def test_p0_analytics_admin_event_spoofing_and_validation_guards(self):
        self.client.force_authenticate(self.student)

        for payload in (
            {'task_code': 'ADMIN', 'action_type': 'G1_SUBMIT'},
            {'task_code': 'G1', 'action_type': 'ADMIN_STUDENT_APPROVE'},
            {'task_code': 'G4', 'action_type': 'LEVEL_UP'},
            {'task_code': 'G5', 'action_type': 'WRITING_GRADE'},
            {'task_code': 'G6', 'action_type': 'LEVEL_EVALUATION_SAVE'},
            {'task_code': 'G1', 'action_type': 'INSTRUCTOR_OVERRIDE'},
            {'task_code': 'G4', 'action_type': 'LEVEL_UP', 'participant_code': 'ADMIN'},
        ):
            resp = self.client.post('/api/analytics/events/', payload, format='json')
            self.assertEqual(resp.status_code, 403, msg=f'Expected 403 for {payload}, got {resp.status_code}')

        for reserved_code in ('ADMIN', 'SYSTEM', 'ROOT', 'ADMIN_01'):
            resp = self.client.post(
                '/api/analytics/events/',
                {'task_code': 'G1', 'action_type': 'G1_SUBMIT', 'participant_code': reserved_code},
                format='json',
            )
            self.assertEqual(resp.status_code, 400)

        # Instructor can log G4-G6 but still cannot log ADMIN actions
        self.client.force_authenticate(self.instructor)
        self.assertEqual(
            self.client.post(
                '/api/analytics/events/',
                {'task_code': 'G4', 'action_type': 'EXAM_ASSIGN'},
                format='json',
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                '/api/analytics/events/',
                {'task_code': 'ADMIN', 'action_type': 'ADMIN_STUDENT_APPROVE'},
                format='json',
            ).status_code,
            403,
        )
        self.client.force_authenticate(self.student)

        now = timezone.now()
        inverted_times = self.client.post(
            '/api/analytics/events/',
            {
                'task_code': 'G1',
                'action_type': 'G1_SUBMIT',
                'started_at': now.isoformat(),
                'finished_at': (now - timedelta(seconds=10)).isoformat(),
            },
            format='json',
        )
        self.assertEqual(inverted_times.status_code, 400)

        non_dict_meta = self.client.post(
            '/api/analytics/events/',
            {'task_code': 'G1', 'action_type': 'G1_SUBMIT', 'metadata': ['not-a-dict']},
            format='json',
        )
        self.assertEqual(non_dict_meta.status_code, 400)

        huge_meta = self.client.post(
            '/api/analytics/events/',
            {'task_code': 'G1', 'action_type': 'G1_SUBMIT', 'metadata': {'blob': 'x' * 9000}},
            format='json',
        )
        self.assertEqual(huge_meta.status_code, 400)

    def test_p1_8_g1_to_g6_real_timestamps_and_durations_are_recorded(self):
        # G1: Kayıt ucu üzerinden started_at gönderilerek gerçek süre ölçümü
        g1_start = timezone.now() - timedelta(seconds=18)
        reg_resp = APIClient().post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Deney',
                'lastName': 'Katilimci',
                'identityNo': '12345098761',
                'email': 'deney.g1@example.com',
                'phone': '05331234567',
                'password': 'StrongPassword123!',
                'language': 'turkce',
                'level': 'B1',
                'started_at': g1_start.isoformat(),
                'participant_code': 'P010',
                'condition': 'B',
                'task_set': 'Set 1',
            },
            format='json',
        )
        self.assertEqual(reg_resp.status_code, 201)
        g1_log = ExperimentEventLog.objects.filter(
            task_code='G1',
            participant_code='P010',
            action_type='STUDENT_REGISTER',
        ).first()
        self.assertIsNotNone(g1_log)
        self.assertIsNotNone(g1_log.started_at)
        self.assertIsNotNone(g1_log.finished_at)
        self.assertGreaterEqual(g1_log.duration_seconds, 17.0)
        self.assertTrue(g1_log.is_success)

        # G2 & G3: Öğrenci oturumuyla zaman damgalı kayıtlar
        self.client.force_authenticate(self.student)
        now = timezone.now()
        for task_code, action_type, seconds in (
            ('G2', 'EXAM_SUBMIT_UI', 42),
            ('G3', 'MATERIAL_DOWNLOAD', 15),
        ):
            resp = self.client.post(
                '/api/analytics/events/',
                {
                    'participant_code': 'P010',
                    'task_code': task_code,
                    'condition': 'B',
                    'task_set': 'Set 1',
                    'action_type': action_type,
                    'started_at': (now - timedelta(seconds=seconds)).isoformat(),
                    'finished_at': now.isoformat(),
                    'is_success': True,
                },
                format='json',
            )
            self.assertEqual(resp.status_code, 201)
            self.assertAlmostEqual(resp.data['duration_seconds'], float(seconds), delta=0.5)

        # G4, G5, G6: Eğitmen oturumuyla zaman damgalı kayıtlar
        self.client.force_authenticate(self.instructor)
        for task_code, action_type, seconds in (
            ('G4', 'EXAM_ASSIGN_UI', 25),
            ('G5', 'WRITING_GRADE_UI', 65),
            ('G6', 'LEVEL_EVALUATION_UI', 31),
        ):
            resp = self.client.post(
                '/api/analytics/events/',
                {
                    'participant_code': 'E001',
                    'task_code': task_code,
                    'condition': 'B',
                    'task_set': 'Set 1',
                    'action_type': action_type,
                    'started_at': (now - timedelta(seconds=seconds)).isoformat(),
                    'finished_at': now.isoformat(),
                    'is_success': True,
                },
                format='json',
            )
            self.assertEqual(resp.status_code, 201)
            self.assertAlmostEqual(resp.data['duration_seconds'], float(seconds), delta=0.5)

        recorded_codes = set(
            ExperimentEventLog.objects.filter(
                task_code__in=('G1', 'G2', 'G3', 'G4', 'G5', 'G6'),
                duration_seconds__gt=0,
            ).values_list('task_code', flat=True)
        )
        self.assertEqual(recorded_codes, {'G1', 'G2', 'G3', 'G4', 'G5', 'G6'})

