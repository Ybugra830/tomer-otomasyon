from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import CustomUser
from analytics.models import ExperimentEventLog
from communications.models import Announcement


class AdminSystemAnnouncementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='comm-admin',
            password='admin-password',
            user_type='ADMIN',
            first_name='Sistem',
            last_name='Yöneticisi',
            is_staff=True,
        )
        cls.instructor = CustomUser.objects.create_user(
            username='comm-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
            first_name='Elif',
            last_name='Kaya',
        )
        cls.instructor.instructor_profile.department = 'turkce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='comm-student',
            password='student-password',
            user_type='STUDENT',
            first_name='Can',
            last_name='Yılmaz',
        )
        cls.student.student_profile.language = 'Türkçe'
        cls.student.student_profile.save(update_fields=['language'])

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_anonymous_cannot_access_admin_announcements(self):
        self.assertEqual(self.client.get('/api/communications/admin/announcements/').status_code, 401)
        self.assertEqual(
            self.client.post(
                '/api/communications/admin/announcements/',
                {'title': 'Test', 'content': 'İçerik'},
                format='json',
            ).status_code,
            401,
        )
        self.assertEqual(self.client.delete('/api/communications/admin/announcements/1/').status_code, 401)

    def test_student_and_instructor_forbidden_from_admin_announcements(self):
        ann = Announcement.objects.create(
            instructor=self.admin,
            title='Mevcut Sistem Duyurusu',
            content='Detay',
            is_system_wide=True,
            target_role='ALL',
        )
        for user in (self.student, self.instructor):
            with self.subTest(user_type=user.user_type):
                self.client.force_authenticate(user)
                self.assertEqual(self.client.get('/api/communications/admin/announcements/').status_code, 403)
                self.assertEqual(
                    self.client.post(
                        '/api/communications/admin/announcements/',
                        {'title': 'Yetkisiz', 'content': 'İçerik'},
                        format='json',
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.client.delete(f'/api/communications/admin/announcements/{ann.id}/').status_code,
                    403,
                )

    def test_admin_can_publish_list_persist_and_delete_system_announcements_with_event_logs(self):
        self.client.force_authenticate(self.admin)

        create_resp = self.client.post(
            '/api/communications/admin/announcements/',
            {
                'title': 'Dönem Açılış Duyurusu',
                'content': 'Yeni dönem dersleri Pazartesi başlayacaktır.',
                'priority': 'urgent',
                'target_role': 'ALL',
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, 201)
        ann_id = create_resp.data['id']

        # Sayfa yenilemesi simülasyonu: yeniden GET yapıldığında kalıcı ve sayfalı olmalı
        list_resp = self.client.get('/api/communications/admin/announcements/')
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.data['count'], 1)
        self.assertIn('next', list_resp.data)
        self.assertIn('previous', list_resp.data)
        self.assertEqual(list_resp.data['results'][0]['id'], ann_id)
        self.assertEqual(list_resp.data['results'][0]['priority'], 'urgent')
        self.assertEqual(list_resp.data['results'][0]['target_role'], 'ALL')

        # Öğrenci duyuru ekranında sistem geneli duyuru görünmeli
        self.client.force_authenticate(self.student)
        student_resp = self.client.get('/api/communications/student/announcements/')
        self.assertEqual(student_resp.status_code, 200)
        self.assertTrue(any(item['id'] == ann_id for item in student_resp.data))

        # Admin duyuruyu siler ve veritabanından kalıcı olarak silinir
        self.client.force_authenticate(self.admin)
        delete_resp = self.client.delete(f'/api/communications/admin/announcements/{ann_id}/')
        self.assertEqual(delete_resp.status_code, 204)
        self.assertFalse(Announcement.objects.filter(id=ann_id).exists())

        after_delete_list = self.client.get('/api/communications/admin/announcements/')
        self.assertEqual(after_delete_list.data['count'], 0)

        # ExperimentEventLog kayıtları kontrolü
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                action_type='ADMIN_ANNOUNCEMENT_CREATE',
                actor=self.admin,
                target_type='Announcement',
                target_id=str(ann_id),
                is_success=True,
            ).exists()
        )
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                action_type='ADMIN_ANNOUNCEMENT_DELETE',
                actor=self.admin,
                target_type='Announcement',
                target_id=str(ann_id),
                is_success=True,
            ).exists()
        )
