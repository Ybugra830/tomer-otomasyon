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

    def test_admin_announcement_target_role_filters_student_and_instructor_lists(self):
        self.client.force_authenticate(self.admin)

        all_resp = self.client.post(
            '/api/communications/admin/announcements/',
            {'title': 'Genel Duyuru', 'content': 'Herkes için.', 'target_role': 'ALL'},
            format='json',
        )
        student_resp = self.client.post(
            '/api/communications/admin/announcements/',
            {'title': 'Öğrenci Duyurusu', 'content': 'Sadece öğrenciler.', 'target_role': 'STUDENT'},
            format='json',
        )
        instructor_resp = self.client.post(
            '/api/communications/admin/announcements/',
            {'title': 'Eğitmen Duyurusu', 'content': 'Sadece eğitmenler.', 'target_role': 'INSTRUCTOR'},
            format='json',
        )
        self.assertEqual(all_resp.status_code, 201)
        self.assertEqual(student_resp.status_code, 201)
        self.assertEqual(instructor_resp.status_code, 201)
        self.assertEqual(all_resp.data['priority'], 'normal')

        self.client.force_authenticate(self.student)
        stu_list = self.client.get('/api/communications/student/announcements/')
        self.assertEqual(stu_list.status_code, 200)
        stu_ids = {item['id'] for item in stu_list.data}
        self.assertIn(all_resp.data['id'], stu_ids)
        self.assertIn(student_resp.data['id'], stu_ids)
        self.assertNotIn(instructor_resp.data['id'], stu_ids)

        self.client.force_authenticate(self.instructor)
        inst_list = self.client.get('/api/communications/instructor/announcements/')
        self.assertEqual(inst_list.status_code, 200)
        inst_ids = {item['id'] for item in inst_list.data}
        self.assertIn(all_resp.data['id'], inst_ids)
        self.assertIn(instructor_resp.data['id'], inst_ids)
        self.assertNotIn(student_resp.data['id'], inst_ids)


class PersonalEvaluationAnnouncementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.instructor = CustomUser.objects.create_user(
            username='eval-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
            first_name='Zeynep',
            last_name='Demir',
        )
        cls.instructor.instructor_profile.department = 'turkce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.target_student = CustomUser.objects.create_user(
            username='eval-student-a',
            password='student-password',
            user_type='STUDENT',
            first_name='Ali',
            last_name='Veli',
        )
        cls.target_student.student_profile.language = 'Türkçe'
        cls.target_student.student_profile.level = 'A1'
        cls.target_student.student_profile.save(update_fields=['language', 'level'])

        cls.other_student = CustomUser.objects.create_user(
            username='eval-student-b',
            password='student-password',
            user_type='STUDENT',
            first_name='Ayşe',
            last_name='Kaya',
        )
        cls.other_student.student_profile.language = 'Türkçe'
        cls.other_student.student_profile.level = 'A1'
        cls.other_student.student_profile.save(update_fields=['language', 'level'])

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_evaluation_note_is_visible_only_to_target_student_and_not_other_students(self):
        # Genel branş duyurusu her iki öğrenciye de görünmeli
        general_ann = Announcement.objects.create(
            instructor=self.instructor,
            title='Genel Ders Duyurusu',
            content='Yarın ders saat 10:00 da başlayacaktır.',
            is_system_wide=False,
            target_role='STUDENT',
        )

        # Eğitmen target_student için kur değerlendirme notu kaydeder
        self.client.force_authenticate(self.instructor)
        eval_resp = self.client.post(
            f'/api/exams/instructor/student-evaluation/{self.target_student.id}/',
            {
                'grammar_score': 85,
                'reading_score': 80,
                'listening_score': 78,
                'writing_score': 82,
                'speaking_score': 84,
                'is_passed': True,
                'assigned_new_level': 'A2',
                'instructor_notes': 'Konuşma pratiğin çok iyi, A2 kuruna hazırsın.',
            },
            format='json',
        )
        self.assertEqual(eval_resp.status_code, 201)

        # Hedef öğrenci hem genel duyuruyu hem kendi kişisel değerlendirme notunu görmeli
        self.client.force_authenticate(self.target_student)
        target_list_resp = self.client.get('/api/communications/student/announcements/')
        self.assertEqual(target_list_resp.status_code, 200)
        self.assertEqual(len(target_list_resp.data), 2)

        personal_items = [item for item in target_list_resp.data if item['is_personal']]
        self.assertEqual(len(personal_items), 1)
        self.assertEqual(personal_items[0]['title'], 'Kur Değerlendirme Notu (A1 - Geçti)')
        self.assertEqual(personal_items[0]['content'], 'Konuşma pratiğin çok iyi, A2 kuruna hazırsın.')
        self.assertEqual(personal_items[0]['instructor_name'], 'Zeynep Demir')

        target_unread_resp = self.client.get('/api/communications/student/announcements/unread/')
        self.assertEqual(target_unread_resp.status_code, 200)
        self.assertEqual(target_unread_resp.data['total_count'], 2)
        self.assertEqual(target_unread_resp.data['latest_id'], personal_items[0]['id'])

        # Aynı branştaki diğer öğrenci yalnızca genel duyuruyu görmeli, kişisel not sızmamalı
        self.client.force_authenticate(self.other_student)
        other_list_resp = self.client.get('/api/communications/student/announcements/')
        self.assertEqual(other_list_resp.status_code, 200)
        self.assertEqual([item['id'] for item in other_list_resp.data], [general_ann.id])
        self.assertFalse(any(item['is_personal'] for item in other_list_resp.data))

        other_unread_resp = self.client.get('/api/communications/student/announcements/unread/')
        self.assertEqual(other_unread_resp.status_code, 200)
        self.assertEqual(other_unread_resp.data['total_count'], 1)
        self.assertEqual(other_unread_resp.data['latest_id'], general_ann.id)

    def test_evaluation_with_blank_note_does_not_create_personal_announcement(self):
        self.client.force_authenticate(self.instructor)
        eval_resp = self.client.post(
            f'/api/exams/instructor/student-evaluation/{self.target_student.id}/',
            {
                'grammar_score': 55,
                'reading_score': 50,
                'listening_score': 45,
                'writing_score': 50,
                'is_passed': False,
                'assigned_new_level': 'A1',
                'instructor_notes': '   ',
            },
            format='json',
        )
        self.assertEqual(eval_resp.status_code, 201)
        self.assertFalse(
            Announcement.objects.filter(target_student=self.target_student.student_profile).exists()
        )

        self.client.force_authenticate(self.target_student)
        list_resp = self.client.get('/api/communications/student/announcements/')
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.data), 0)

    def test_p2_instructor_can_delete_only_own_non_system_announcement(self):
        admin = CustomUser.objects.create_user(
            username='p2-comm-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
        )
        other_inst = CustomUser.objects.create_user(
            username='p2-comm-other-inst',
            password='InstPassword123!',
            user_type='INSTRUCTOR',
        )
        other_inst.instructor_profile.department = 'ingilizce'
        other_inst.instructor_profile.save()

        own_ann = Announcement.objects.create(
            instructor=self.instructor,
            title='Kendi Duyurum',
            content='İçerik',
            is_system_wide=False,
            target_role='STUDENT',
        )
        other_ann = Announcement.objects.create(
            instructor=other_inst,
            title='Başka Eğitmen Duyurusu',
            content='İçerik',
            is_system_wide=False,
            target_role='STUDENT',
        )
        sys_ann = Announcement.objects.create(
            instructor=admin,
            title='Sistem Duyurusu',
            content='Genel',
            is_system_wide=True,
            target_role='ALL',
        )

        # Öğrenci silemez (403)
        self.client.force_authenticate(self.target_student)
        self.assertEqual(
            self.client.delete(f'/api/communications/instructor/announcements/{own_ann.id}/').status_code,
            403,
        )

        # Eğitmen başka eğitmenin veya sistemin duyurusunu silemez (403)
        self.client.force_authenticate(self.instructor)
        self.assertEqual(
            self.client.delete(f'/api/communications/instructor/announcements/{other_ann.id}/').status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f'/api/communications/instructor/announcements/{sys_ann.id}/').status_code,
            403,
        )

        # Eğitmen kendi duyurusunu silebilir (204)
        ok_del = self.client.delete(f'/api/communications/instructor/announcements/{own_ann.id}/')
        self.assertEqual(ok_del.status_code, 204)
        self.assertFalse(Announcement.objects.filter(id=own_ann.id).exists())
        self.assertTrue(Announcement.objects.filter(id=other_ann.id).exists())
        self.assertTrue(Announcement.objects.filter(id=sys_ann.id).exists())

