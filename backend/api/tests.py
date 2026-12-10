from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import CustomUser
from education.models import CourseMaterial, MaterialCategory


class ApiAndEducationRBACSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='api-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.instructor = CustomUser.objects.create_user(
            username='api-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
        )
        cls.instructor.instructor_profile.department = 'turkce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='11122233344',
            password='student-password',
            user_type='STUDENT',
            first_name='Zeynep',
            last_name='Demir',
            is_active=False,
        )
        cls.student.student_profile.language = 'Türkçe'
        cls.student.student_profile.level = 'A1'
        cls.student.student_profile.identity_no = '11122233344'
        cls.student.student_profile.save(update_fields=['language', 'level', 'identity_no'])

        cls.category = MaterialCategory.objects.create(name='Gramer', icon_type='pdf')
        cls.material = CourseMaterial.objects.create(
            title='A1 Ders Notu',
            category=cls.category,
            language='turkce',
            level='A1',
            uploaded_by=cls.instructor,
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_lookup_endpoints_allow_anonymous_access(self):
        for endpoint in (
            '/api/uyruklar/',
            '/api/diller/',
            '/api/seviyeler/',
            '/api/subeler/',
            '/api/indirimler/',
            '/api/sinav-turleri/',
        ):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)
                self.assertEqual(response.status_code, 200)

    def test_legacy_insecure_ogrenci_login_endpoint_is_removed(self):
        response = self.client.post(
            '/api/ogrenci-login/',
            {'tc_pasaport_no': '11122233344', 'soyad': 'Demir'},
            format='json',
        )
        self.assertEqual(response.status_code, 404)

    def test_anonymous_cannot_access_admin_endpoints(self):
        self.assertEqual(self.client.get('/api/admin/dashboard-stats/').status_code, 401)
        self.assertEqual(self.client.get('/api/admin-dashboard-bekleyenler/').status_code, 401)
        self.assertEqual(self.client.get(f'/api/basvuru-detay/{self.student.username}/').status_code, 401)
        self.assertEqual(
            self.client.post(
                f'/api/basvuru-incele/{self.student.username}/',
                {'action': 'approve'},
                format='json',
            ).status_code,
            401,
        )

    def test_student_and_instructor_are_forbidden_from_admin_endpoints(self):
        for user in (self.student, self.instructor):
            with self.subTest(user_type=user.user_type):
                self.client.force_authenticate(user)
                self.assertEqual(self.client.get('/api/admin/dashboard-stats/').status_code, 403)
                self.assertEqual(self.client.get('/api/admin-dashboard-bekleyenler/').status_code, 403)
                self.assertEqual(self.client.get(f'/api/basvuru-detay/{self.student.username}/').status_code, 403)
                self.assertEqual(
                    self.client.post(
                        f'/api/basvuru-incele/{self.student.username}/',
                        {'action': 'approve'},
                        format='json',
                    ).status_code,
                    403,
                )

    def test_admin_can_access_dashboard_and_review_applications(self):
        self.client.force_authenticate(self.admin)

        stats_response = self.client.get('/api/admin/dashboard-stats/')
        self.assertEqual(stats_response.status_code, 200)
        self.assertIn('total_students', stats_response.data)

        list_response = self.client.get('/api/admin-dashboard-bekleyenler/')
        self.assertEqual(list_response.status_code, 200)

        detail_response = self.client.get(f'/api/basvuru-detay/{self.student.username}/')
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data['aday']['tc_pasaport_no'], self.student.username)

        missing_detail = self.client.get('/api/basvuru-detay/99999999999/')
        self.assertEqual(missing_detail.status_code, 404)

        invalid_action = self.client.post(
            f'/api/basvuru-incele/{self.student.username}/',
            {'action': 'unknown'},
            format='json',
        )
        self.assertEqual(invalid_action.status_code, 400)

        approve_response = self.client.post(
            f'/api/basvuru-incele/{self.student.username}/',
            {'action': 'approve'},
            format='json',
        )
        self.assertEqual(approve_response.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_active)

    def test_student_note_view_requires_student_role(self):
        self.assertEqual(
            self.client.get(f'/api/education/notes/?material_id={self.material.id}').status_code,
            401,
        )

        for non_student in (self.admin, self.instructor):
            with self.subTest(user_type=non_student.user_type):
                self.client.force_authenticate(non_student)
                self.assertEqual(
                    self.client.get(f'/api/education/notes/?material_id={self.material.id}').status_code,
                    403,
                )
                self.assertEqual(
                    self.client.post(
                        '/api/education/notes/',
                        {'material_id': self.material.id, 'note_text': 'Yetkisiz not'},
                        format='json',
                    ).status_code,
                    403,
                )

        self.student.student_profile.confirmed_level = 'A1'
        self.student.student_profile.save(update_fields=['confirmed_level'])
        self.client.force_authenticate(self.student)
        post_response = self.client.post(
            '/api/education/notes/',
            {'material_id': self.material.id, 'note_text': 'Kendi notum'},
            format='json',
        )
        self.assertEqual(post_response.status_code, 200)
        get_response = self.client.get(f'/api/education/notes/?material_id={self.material.id}')
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.data['note_text'], 'Kendi notum')



class AdminSingleSourceAndPaginationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='ssot-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.pending_student = CustomUser.objects.create_user(
            username='20000000001',
            password='pw',
            user_type='STUDENT',
            first_name='Bekleyen',
            last_name='Ogrenci',
            is_active=False,
        )
        cls.pending_student.student_profile.language = 'Türkçe'
        cls.pending_student.student_profile.level = 'A1'
        cls.pending_student.student_profile.approval_status = 'BEKLIYOR'
        cls.pending_student.student_profile.is_approved = False
        cls.pending_student.student_profile.save()

        cls.approved_student = CustomUser.objects.create_user(
            username='20000000002',
            password='pw',
            user_type='STUDENT',
            first_name='Onayli',
            last_name='Ogrenci',
            is_active=True,
        )
        cls.approved_student.student_profile.language = 'İngilizce'
        cls.approved_student.student_profile.level = 'B1'
        cls.approved_student.student_profile.approval_status = 'ONAYLANDI'
        cls.approved_student.student_profile.is_approved = True
        cls.approved_student.student_profile.save()

        cls.to_reject_student = CustomUser.objects.create_user(
            username='20000000003',
            password='pw',
            user_type='STUDENT',
            first_name='Reddedilecek',
            last_name='Ogrenci',
            is_active=False,
        )
        cls.to_reject_student.student_profile.language = 'Almanca'
        cls.to_reject_student.student_profile.level = 'A2'
        cls.to_reject_student.student_profile.approval_status = 'BEKLIYOR'
        cls.to_reject_student.student_profile.is_approved = False
        cls.to_reject_student.student_profile.save()

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_dashboard_stats_and_student_list_share_single_source_with_pagination_and_no_n_plus_one(self):
        stats_resp = self.client.get('/api/admin/dashboard-stats/')
        self.assertEqual(stats_resp.status_code, 200)
        self.assertEqual(stats_resp.data['total_students'], 3)
        self.assertEqual(stats_resp.data['pending_approvals'], 2)
        self.assertEqual(stats_resp.data['approved_students'], 1)
        self.assertEqual(stats_resp.data['rejected_students'], 0)
        self.assertIn('language_distribution', stats_resp.data)

        # Sayfalı öğrenci listesi ve N+1 sorgu kontrolü (count + select_related sayfası <= 3 sorgu)
        with self.assertNumQueries(2):
            list_resp = self.client.get('/api/admin-dashboard-bekleyenler/?status=BEKLIYOR&page_size=1')

        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.data['count'], stats_resp.data['pending_approvals'])
        self.assertEqual(len(list_resp.data['results']), 1)
        self.assertIsNotNone(list_resp.data['next'])
        self.assertIsNone(list_resp.data['previous'])

    def test_approve_and_reject_persist_and_write_experiment_event_logs(self):
        from analytics.models import ExperimentEventLog

        # Onaylama
        approve_resp = self.client.post(
            f'/api/basvuru-incele/{self.pending_student.username}/',
            {'action': 'approve'},
            format='json',
        )
        self.assertEqual(approve_resp.status_code, 200)
        self.assertEqual(approve_resp.data['durum'], 'ONAYLANDI')

        # Reddetme (Madde 10: kullanıcı ve bağlı kayıtları veritabanından kalıcı olarak silinir)
        rejected_user_id = self.to_reject_student.id
        rejected_username = self.to_reject_student.username
        with self.captureOnCommitCallbacks(execute=True):
            reject_resp = self.client.post(
                f'/api/basvuru-incele/{rejected_username}/',
                {'action': 'reject'},
                format='json',
            )
        self.assertEqual(reject_resp.status_code, 200)
        self.assertEqual(reject_resp.data['durum'], 'SILINDI')
        self.assertTrue(reject_resp.data['deleted'])

        # Kullanıcı, profil ve olay günlüğü tamamen temizlenmiş olmalı
        self.assertFalse(CustomUser.objects.filter(id=rejected_user_id).exists())
        self.assertFalse(
            ExperimentEventLog.objects.filter(target_id=str(rejected_user_id)).exists()
        )

        # Dashboard & StudentManagement tutarlılık kontrolü
        stats_after = self.client.get('/api/admin/dashboard-stats/').data
        self.assertEqual(stats_after['pending_approvals'], 0)
        self.assertEqual(stats_after['approved_students'], 2)
        self.assertEqual(stats_after['rejected_students'], 0)

        rejected_list = self.client.get('/api/admin-dashboard-bekleyenler/?status=REDDEDILDI').data
        self.assertEqual(rejected_list['count'], 0)

        # Onay için ExperimentEventLog kaydı mevcut
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                action_type='ADMIN_STUDENT_APPROVE',
                actor=self.admin,
                target_id=str(self.pending_student.id),
                is_success=True,
            ).exists()
        )


class HealthCheckApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_endpoint_allows_anonymous_and_returns_ok(self):
        response = self.client.get('/api/health/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'status': 'ok', 'database': 'ok'})
        self.assertIn('no-store', response['Cache-Control'])

    def test_health_endpoint_returns_503_when_database_fails(self):
        from unittest.mock import patch

        with patch('api.views.connection.cursor', side_effect=Exception('DB down')):
            with self.assertLogs('api.views', level='ERROR'):
                response = self.client.get('/api/health/')

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data, {'status': 'error', 'database': 'error'})
        self.assertIn('no-store', response['Cache-Control'])


class P0ApiApplicationAndSerializerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_api_serializers_importable_and_process_application_validates_and_creates_profile(self):
        import shutil
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from api.models import Aday, Dil, Seviye, Sube

        dil = Dil.objects.create(ad='İngilizce')
        seviye = Seviye.objects.create(ad='B1')
        sube = Sube.objects.create(ad='Merkez', egitim_sekli='YUZYUZE')
        admin = CustomUser.objects.create_user(
            username='p0-api-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
        )

        temp_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
        with override_settings(MEDIA_ROOT=temp_dir):
            bad_file_resp = self.client.post(
                '/api/basvuru-yap/',
                {
                    'tc_pasaport_no': '55544433322',
                    'ad': 'Deniz',
                    'soyad': 'Kaya',
                    'password': 'StrongPassword123!',
                    'basvuru_tipi': 'Kurs Ön Kayıt',
                    'egitim_sekli': 'Yüz Yüze',
                    'kimlik_dosyasi': SimpleUploadedFile('evil.exe', b'MZ-binary'),
                },
                format='multipart',
            )
            self.assertEqual(bad_file_resp.status_code, 400)

            ok_resp = self.client.post(
                '/api/basvuru-yap/',
                {
                    'tc_pasaport_no': '55544433322',
                    'ad': 'Deniz',
                    'soyad': 'Kaya',
                    'eposta': 'deniz@example.com',
                    'telefon1': '05551234567',
                    'password': 'StrongPassword123!',
                    'basvuru_tipi': 'Kurs Ön Kayıt',
                    'egitim_sekli': 'Yüz Yüze',
                    'dil': str(dil.id),
                    'seviye': str(seviye.id),
                    'sube': str(sube.id),
                    'kimlik_dosyasi': SimpleUploadedFile('kimlik.pdf', b'%PDF-1.4-valid-doc'),
                },
                format='multipart',
            )
            self.assertEqual(ok_resp.status_code, 201)

            user = CustomUser.objects.select_related('student_profile').get(username='55544433322')
            self.assertFalse(user.is_active)
            self.assertEqual(user.student_profile.language, 'İngilizce')
            self.assertEqual(user.student_profile.level, 'B1')
            self.assertEqual(user.student_profile.estimated_level, 'B1')
            self.assertTrue(user.student_profile.identity_document.name)
            with user.student_profile.identity_document.open('rb') as handle:
                self.assertEqual(handle.read(), b'%PDF-1.4-valid-doc')

            # Duplicate TC/pasaport MUST NOT overwrite existing Aday
            dup_resp = self.client.post(
                '/api/basvuru-yap/',
                {
                    'tc_pasaport_no': '55544433322',
                    'ad': 'Saldırgan',
                    'soyad': 'Değiştir',
                    'password': 'StrongPassword123!',
                    'basvuru_tipi': 'Kurs Ön Kayıt',
                    'egitim_sekli': 'Yüz Yüze',
                },
                format='multipart',
            )
            self.assertEqual(dup_resp.status_code, 400)
            aday = Aday.objects.get(tc_pasaport_no='55544433322')
            self.assertEqual(aday.ad, 'Deniz')

            self.client.force_authenticate(admin)
            detail_resp = self.client.get('/api/basvuru-detay/55544433322/')
            self.assertEqual(detail_resp.status_code, 200)
            self.assertIn('/api/accounts/documents/', detail_resp.data['basvurular'][0]['kimlik_dosyasi_download_url'])

    def test_p1_6_instructor_dashboard_summary_has_no_fake_unread_messages(self):
        instructor = CustomUser.objects.create_user(
            username='dash-no-msg-inst',
            password='StrongPassword123!',
            user_type='INSTRUCTOR',
            is_active=True,
        )
        instructor.instructor_profile.department = 'turkce'
        instructor.instructor_profile.save()

        self.client.force_authenticate(instructor)
        resp = self.client.get('/api/instructor-dashboard-summary/')
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('unread_messages', resp.data['stats'])
        self.assertIn('active_students', resp.data['stats'])
        self.assertIn('pending_assignments', resp.data['stats'])


class P2InfrastructureConfigTests(TestCase):
    def test_p2_turkish_locale_timezone_and_optional_redis_cache_config(self):
        from django.conf import settings
        from tomer_core.settings import build_caches_config

        self.assertEqual(settings.LANGUAGE_CODE, 'tr-tr')
        self.assertEqual(settings.TIME_ZONE, 'Europe/Istanbul')
        self.assertTrue(settings.USE_I18N)
        self.assertTrue(settings.USE_TZ)

        local_cache = build_caches_config('')
        self.assertEqual(
            local_cache['default']['BACKEND'],
            'django.core.cache.backends.locmem.LocMemCache',
        )

        redis_cache = build_caches_config('redis://localhost:6379/1')
        self.assertEqual(
            redis_cache['default']['BACKEND'],
            'django.core.cache.backends.redis.RedisCache',
        )
        self.assertEqual(redis_cache['default']['LOCATION'], 'redis://localhost:6379/1')

