from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from .models import CustomUser


class AuthenticatedProfileTests(TestCase):
    def setUp(self):
        cache.clear()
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


class AccountsRBACSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='rbac-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.instructor = CustomUser.objects.create_user(
            username='rbac-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
            first_name='Ayşe',
            last_name='Hoca',
            email='ayse@example.edu',
        )
        cls.instructor.instructor_profile.department = 'turkce'
        cls.instructor.instructor_profile.sicil_no = 'SICIL-001'
        cls.instructor.instructor_profile.save(update_fields=['department', 'sicil_no'])

        cls.student = CustomUser.objects.create_user(
            username='rbac-student',
            password='student-password',
            user_type='STUDENT',
            first_name='Ali',
            last_name='Öğrenci',
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _new_instructor_payload(self, suffix='1'):
        return {
            'first_name': 'Mehmet',
            'last_name': 'Eğitmen',
            'username': f'9990000000{suffix}',
            'email': f'mehmet{suffix}@example.edu',
            'sicil_no': f'SCL-{suffix}',
            'department': 'ingilizce',
        }

    def test_anonymous_cannot_access_protected_account_endpoints(self):
        self.assertEqual(
            self.client.post('/api/accounts/instructor/create/', self._new_instructor_payload('a'), format='json').status_code,
            401,
        )
        self.assertEqual(self.client.get('/api/accounts/instructor/list/').status_code, 401)
        self.assertEqual(self.client.get('/api/accounts/profile/').status_code, 401)
        self.assertEqual(
            self.client.post('/api/accounts/profile/update/', {'phone': '5550000000'}, format='json').status_code,
            401,
        )

    def test_student_forbidden_from_instructor_management_but_can_update_own_profile(self):
        self.client.force_authenticate(self.student)

        self.assertEqual(
            self.client.post('/api/accounts/instructor/create/', self._new_instructor_payload('s'), format='json').status_code,
            403,
        )
        self.assertEqual(self.client.get('/api/accounts/instructor/list/').status_code, 403)

        update_response = self.client.post(
            '/api/accounts/profile/update/',
            {'father_name': 'Hasan', 'mother_name': 'Fatma', 'place_of_birth': 'Malatya'},
            format='json',
        )
        self.assertEqual(update_response.status_code, 200)

    def test_instructor_forbidden_from_admin_instructor_management_and_student_profile_update(self):
        self.client.force_authenticate(self.instructor)

        self.assertEqual(
            self.client.post('/api/accounts/instructor/create/', self._new_instructor_payload('i'), format='json').status_code,
            403,
        )
        self.assertEqual(self.client.get('/api/accounts/instructor/list/').status_code, 403)
        self.assertEqual(
            self.client.post('/api/accounts/profile/update/', {'phone': '5551112233'}, format='json').status_code,
            403,
        )

    def test_admin_can_list_and_create_instructors_but_cannot_update_student_profile(self):
        self.client.force_authenticate(self.admin)

        list_response = self.client.get('/api/accounts/instructor/list/')
        self.assertEqual(list_response.status_code, 200)
        self.assertIn('results', list_response.data)
        self.assertIn('count', list_response.data)
        self.assertTrue(any(item['sicil_no'] == 'SICIL-001' for item in list_response.data['results']))

        create_response = self.client.post(
            '/api/accounts/instructor/create/',
            self._new_instructor_payload('ok'),
            format='json',
        )
        self.assertEqual(create_response.status_code, 201)
        self.assertIn('temporary_password', create_response.data)
        self.assertNotEqual(create_response.data['temporary_password'], '9990000000ok')
        self.assertTrue(create_response.data['must_change_password'])
        self.assertTrue(CustomUser.objects.filter(username='9990000000ok', user_type='INSTRUCTOR').exists())

        self.assertEqual(
            self.client.post('/api/accounts/profile/update/', {'phone': '5551112233'}, format='json').status_code,
            403,
        )

    def test_token_endpoint_enforces_auth_rate_throttle(self):
        for _ in range(10):
            resp = self.client.post(
                '/api/token/',
                {'username': 'rbac-admin', 'password': 'wrong-password'},
                format='json',
            )
            self.assertEqual(resp.status_code, 401)

        throttled = self.client.post(
            '/api/token/',
            {'username': 'rbac-admin', 'password': 'wrong-password'},
            format='json',
        )
        self.assertEqual(throttled.status_code, 429)



class InstructorManagementFaz2Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='faz2-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.student = CustomUser.objects.create_user(
            username='faz2-student',
            password='student-password',
            user_type='STUDENT',
        )
        cls.other_instructor = CustomUser.objects.create_user(
            username='faz2-other-inst',
            password='instructor-password',
            user_type='INSTRUCTOR',
            email='other.inst@example.edu',
        )
        cls.other_instructor.instructor_profile.department = 'turkce'
        cls.other_instructor.instructor_profile.sicil_no = 'SCL-OTHER'
        cls.other_instructor.instructor_profile.save(update_fields=['department', 'sicil_no'])

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_non_admin_cannot_patch_or_delete_instructor(self):
        target_id = self.other_instructor.id
        self.assertEqual(
            self.client.patch(f'/api/accounts/instructor/{target_id}/', {'first_name': 'X'}, format='json').status_code,
            401,
        )
        self.assertEqual(
            self.client.delete(f'/api/accounts/instructor/{target_id}/').status_code,
            401,
        )

        for non_admin in (self.student, self.other_instructor):
            with self.subTest(user_type=non_admin.user_type):
                self.client.force_authenticate(non_admin)
                self.assertEqual(
                    self.client.patch(
                        f'/api/accounts/instructor/{target_id}/',
                        {'first_name': 'Hack'},
                        format='json',
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    self.client.delete(f'/api/accounts/instructor/{target_id}/').status_code,
                    403,
                )

    def test_instructor_lifecycle_temp_password_force_change_update_deactivate_delete_and_logs(self):
        from analytics.models import ExperimentEventLog
        from communications.models import Announcement

        self.client.force_authenticate(self.admin)

        # 1. Oluşturma -> güçlü geçici şifre (TC değil) + must_change_password=True
        create_resp = self.client.post(
            '/api/accounts/instructor/create/',
            {
                'first_name': 'Ahmet',
                'last_name': 'Yıldız',
                'username': '44455566677',
                'email': 'ahmet.yildiz@ozal.edu.tr',
                'sicil_no': 'SCL-4455',
                'department': 'almanca',
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, 201)
        temp_password = create_resp.data['temporary_password']
        instructor_id = create_resp.data['instructor']['id']
        self.assertGreaterEqual(len(temp_password), 12)
        self.assertNotEqual(temp_password, '44455566677')
        self.assertTrue(create_resp.data['must_change_password'])

        # Liste yanıtında geçici şifre kesinlikle dönmez
        list_resp = self.client.get('/api/accounts/instructor/list/')
        self.assertEqual(list_resp.status_code, 200)
        created_row = next(r for r in list_resp.data['results'] if r['id'] == instructor_id)
        self.assertNotIn('temporary_password', created_row)
        self.assertEqual(created_row['department'], 'almanca')

        # 2. Geçici şifre ile giriş -> must_change_password=True; şifre değiştirme -> False
        anon_client = APIClient()
        login_resp = anon_client.post(
            '/api/accounts/login/instructor/',
            {'username': 'ahmet.yildiz@ozal.edu.tr', 'password': temp_password},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertTrue(login_resp.data['must_change_password'])
        self.assertTrue(login_resp.data['is_first_login'])

        anon_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}")
        change_resp = anon_client.post(
            '/api/accounts/instructor/change-password/',
            {'new_password': 'YeniGucluSifre123!'},
            format='json',
        )
        self.assertEqual(change_resp.status_code, 200)
        created_user = CustomUser.objects.get(id=instructor_id)
        self.assertFalse(created_user.must_change_password)
        self.assertFalse(created_user.is_first_login)

        # 3. PATCH ile güncelleme + kalıcılık doğrulaması
        patch_resp = self.client.patch(
            f'/api/accounts/instructor/{instructor_id}/',
            {'first_name': 'Ahmet Can', 'department': 'ingilizce'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, 200)
        reloaded = self.client.get(f'/api/accounts/instructor/{instructor_id}/')
        self.assertEqual(reloaded.status_code, 200)
        self.assertEqual(reloaded.data['first_name'], 'Ahmet Can')
        self.assertEqual(reloaded.data['department'], 'ingilizce')

        # 4. Varsayılan DELETE -> pasife alma (is_active=False) + giriş engeli
        deactivate_resp = self.client.delete(f'/api/accounts/instructor/{instructor_id}/')
        self.assertEqual(deactivate_resp.status_code, 200)
        self.assertFalse(deactivate_resp.data['instructor']['is_active'])

        blocked_login = APIClient().post(
            '/api/accounts/login/instructor/',
            {'username': 'ahmet.yildiz@ozal.edu.tr', 'password': 'YeniGucluSifre123!'},
            format='json',
        )
        self.assertEqual(blocked_login.status_code, 401)

        # 5. İlişkili kayıt varken ?hard=true eğitmeni ve bağlı tüm kayıtlarını kalıcı olarak siler
        Announcement.objects.create(instructor=created_user, title='Duyuru', content='Metin')
        hard_delete_with_records = self.client.delete(
            f'/api/accounts/instructor/{instructor_id}/?hard=true'
        )
        self.assertEqual(hard_delete_with_records.status_code, 204)
        self.assertFalse(CustomUser.objects.filter(id=instructor_id).exists())
        self.assertFalse(Announcement.objects.filter(instructor_id=instructor_id).exists())

        # 6. İlişkili kaydı olmayan eğitmende ?hard=true -> 204 kalıcı silme
        clean_create = self.client.post(
            '/api/accounts/instructor/create/',
            {
                'first_name': 'Silinecek',
                'last_name': 'Hoca',
                'username': '55566677788',
                'email': 'silinecek@ozal.edu.tr',
                'sicil_no': 'SCL-DEL',
                'department': 'turkce',
            },
            format='json',
        )
        clean_id = clean_create.data['instructor']['id']
        hard_delete_resp = self.client.delete(f'/api/accounts/instructor/{clean_id}/?hard=true')
        self.assertEqual(hard_delete_resp.status_code, 204)
        self.assertFalse(CustomUser.objects.filter(id=clean_id).exists())

        # 7. Kalıcı silinen kullanıcıların hedef alındığı logların temizlendiğini doğrula
        self.assertFalse(
            ExperimentEventLog.objects.filter(target_id=str(instructor_id)).exists()
        )
        self.assertFalse(
            ExperimentEventLog.objects.filter(target_id=str(clean_id)).exists()
        )



class AdminLoginAndSessionRestoreTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_admin_login_and_restore_session_returns_admin_identity_on_me_and_profile(self):
        admin = CustomUser.objects.create_user(
            username='panel-admin',
            password='AdminStrongPassword123!',
            user_type='ADMIN',
            first_name='Zeynel',
            last_name='Yönetici',
            is_staff=True,
        )

        token_resp = self.client.post(
            '/api/token/',
            {'username': 'panel-admin', 'password': 'AdminStrongPassword123!'},
            format='json',
        )
        self.assertEqual(token_resp.status_code, 200)
        access_token = token_resp.data['access']

        # AdminLogin sonrası ve sayfa yenileme (restoreSession) simülasyonu
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        for endpoint in ('/api/accounts/me/', '/api/accounts/profile/'):
            with self.subTest(endpoint=endpoint):
                resp = self.client.get(endpoint)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['id'], admin.id)
                self.assertEqual(resp.data['username'], 'panel-admin')
                self.assertEqual(resp.data['user_type'], 'ADMIN')
                self.assertEqual(resp.data['first_name'], 'Zeynel')
                self.assertEqual(resp.data['last_name'], 'Yönetici')
                self.assertTrue(resp.data['is_staff'])
                self.assertFalse(resp.data['is_superuser'])
                self.assertEqual(resp.data['user']['user_type'], 'ADMIN')
                self.assertEqual(resp.data['user']['id'], admin.id)
                self.assertIn('no-store', resp['Cache-Control'])

    def test_superuser_with_default_student_user_type_resolves_as_admin_and_not_counted_as_student(self):
        # Django createsuperuser davranışı: user_type varsayılanı STUDENT kalır, is_superuser=True olur
        superuser = CustomUser.objects.create_superuser(
            username='django-root-admin',
            email='root@ozal.edu.tr',
            password='RootSuperPassword123!',
            first_name='Root',
            last_name='Admin',
        )
        self.assertEqual(superuser.user_type, 'STUDENT')
        self.assertTrue(superuser.is_superuser)

        token_resp = self.client.post(
            '/api/token/',
            {'username': 'django-root-admin', 'password': 'RootSuperPassword123!'},
            format='json',
        )
        self.assertEqual(token_resp.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_resp.data['access']}")

        for endpoint in ('/api/accounts/me/', '/api/accounts/profile/'):
            with self.subTest(endpoint=endpoint):
                resp = self.client.get(endpoint)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['user_type'], 'ADMIN')
                self.assertTrue(resp.data['is_superuser'])
                self.assertTrue(resp.data['is_staff'])
                self.assertEqual(resp.data['user']['user_type'], 'ADMIN')
                self.assertTrue(resp.data['user']['is_superuser'])

        # Süper kullanıcı admin istatistik ve öğrenci listesine öğrenci olarak karışmamalı
        stats_resp = self.client.get('/api/admin/dashboard-stats/')
        self.assertEqual(stats_resp.status_code, 200)
        self.assertEqual(stats_resp.data['total_students'], 0)

        students_resp = self.client.get('/api/admin-dashboard-bekleyenler/')
        self.assertEqual(students_resp.status_code, 200)
        self.assertEqual(students_resp.data['count'], 0)

    def test_instructor_restore_session_via_me_returns_200_and_department(self):
        instructor = CustomUser.objects.create_user(
            username='me-instructor',
            password='InstPassword123!',
            user_type='INSTRUCTOR',
            first_name='Merve',
            last_name='Hoca',
        )
        instructor.instructor_profile.department = 'ingilizce'
        instructor.instructor_profile.save(update_fields=['department'])

        self.client.force_authenticate(instructor)
        resp = self.client.get('/api/accounts/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['user_type'], 'INSTRUCTOR')
        self.assertFalse(resp.data['is_superuser'])
        self.assertEqual(resp.data['department'], 'ingilizce')
        self.assertEqual(resp.data['user']['department'], 'ingilizce')


class StudentAuthRegistrationAndDashboardRegressionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = CustomUser.objects.create_user(
            username='reg-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
            is_superuser=True,
        )

    def test_bug02_rejected_and_pending_students_blocked_from_student_login(self):
        student = CustomUser.objects.create_user(
            username='99988877766',
            password='StudentPassword123!',
            user_type='STUDENT',
            is_active=False,
        )
        student.student_profile.approval_status = 'BEKLIYOR'
        student.student_profile.is_approved = False
        student.student_profile.save(update_fields=['approval_status', 'is_approved'])

        # Pending (is_active=False) -> 403
        pending_resp = self.client.post(
            '/api/accounts/login/student/',
            {'tc_pasaport_no': '99988877766', 'password': 'StudentPassword123!'},
            format='json',
        )
        self.assertEqual(pending_resp.status_code, 403)

        # Rejected (REDDEDILDI, is_active=False) -> 403
        student.student_profile.approval_status = 'REDDEDILDI'
        student.student_profile.save(update_fields=['approval_status'])
        rejected_resp = self.client.post(
            '/api/accounts/login/student/',
            {'tc_pasaport_no': '99988877766', 'password': 'StudentPassword123!'},
            format='json',
        )
        self.assertEqual(rejected_resp.status_code, 403)

        # Approved (ONAYLANDI, is_active=True) -> 200
        student.is_active = True
        student.save(update_fields=['is_active'])
        student.student_profile.approval_status = 'ONAYLANDI'
        student.student_profile.is_approved = True
        student.student_profile.save(update_fields=['approval_status', 'is_approved'])
        ok_resp = self.client.post(
            '/api/accounts/login/student/',
            {'tc_pasaport_no': '99988877766', 'password': 'StudentPassword123!'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn('access', ok_resp.data)

    def test_bug03_and_bug06_student_register_validation_pending_status_and_g1_log(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from analytics.models import ExperimentEventLog

        # Invalid email -> 400
        bad_email = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Ali',
                'lastName': 'Veli',
                'identityNo': '11122233344',
                'email': 'abc@',
                'password': 'StrongPassword123!',
            },
            format='json',
        )
        self.assertEqual(bad_email.status_code, 400)

        # Disallowed file extension (.exe) -> 400
        exe_file = SimpleUploadedFile('malware.exe', b'MZfake', content_type='application/octet-stream')
        bad_ext = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Ali',
                'lastName': 'Veli',
                'identityNo': '11122233345',
                'email': 'ali@example.com',
                'password': 'StrongPassword123!',
                'identify_document': exe_file,
            },
            format='multipart',
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Oversized file (>5 MB) -> 400
        big_pdf = SimpleUploadedFile('big.pdf', b'%PDF-1.4\n' + b'0' * (6 * 1024 * 1024), content_type='application/pdf')
        bad_size = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Ali',
                'lastName': 'Veli',
                'identityNo': '11122233346',
                'email': 'ali2@example.com',
                'password': 'StrongPassword123!',
                'identify_document': big_pdf,
            },
            format='multipart',
        )
        self.assertEqual(bad_size.status_code, 400)

        # Valid registration with PDF -> 201, BEKLIYOR, is_active=False, G1 event logged
        valid_pdf = SimpleUploadedFile('kimlik.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf')
        ok_resp = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Ayse',
                'lastName': 'Yilmaz',
                'identityNo': '11122233347',
                'email': 'ayse@example.com',
                'password': 'StrongPassword123!',
                'language': 'İngilizce',
                'level': 'A1',
                'identify_document': valid_pdf,
            },
            format='multipart',
        )
        self.assertEqual(ok_resp.status_code, 201)
        self.assertEqual(ok_resp.data['approval_status'], 'BEKLIYOR')

        created_user = CustomUser.objects.select_related('student_profile').get(username='11122233347')
        self.assertFalse(created_user.is_active)
        self.assertFalse(created_user.student_profile.is_approved)
        self.assertEqual(created_user.student_profile.approval_status, 'BEKLIYOR')
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G1',
                action_type='STUDENT_REGISTER',
                actor=created_user,
                is_success=True,
            ).exists()
        )

    def test_bug05_dashboard_stats_exclude_orphan_users_without_profiles(self):
        # Create normal student & instructor (signals create profiles)
        student = CustomUser.objects.create_user(
            username='valid-stu-01',
            password='Password123!',
            user_type='STUDENT',
        )
        student.student_profile.approval_status = 'ONAYLANDI'
        student.student_profile.save(update_fields=['approval_status'])

        orphan_student = CustomUser.objects.create_user(
            username='orphan-stu-01',
            password='Password123!',
            user_type='STUDENT',
        )
        orphan_student.student_profile.delete()

        instructor = CustomUser.objects.create_user(
            username='valid-inst-01',
            password='Password123!',
            user_type='INSTRUCTOR',
            email='valid.inst@example.com',
        )
        instructor.instructor_profile.department = 'turkce'
        instructor.instructor_profile.sicil_no = 'SCL-VALID-01'
        instructor.instructor_profile.save(update_fields=['department', 'sicil_no'])

        orphan_instructor = CustomUser.objects.create_user(
            username='orphan-inst-01',
            password='Password123!',
            user_type='INSTRUCTOR',
            email='orphan.inst@example.com',
        )
        orphan_instructor.instructor_profile.delete()

        self.client.force_authenticate(self.admin)
        stats = self.client.get('/api/admin/dashboard-stats/').data
        inst_list = self.client.get('/api/accounts/instructor/list/').data

        self.assertEqual(
            stats['total_students'],
            stats['pending_approvals'] + stats['approved_students'] + stats['rejected_students'],
        )
        self.assertEqual(stats['total_students'], 1)
        self.assertEqual(stats['active_instructors'], inst_list['count'])
        self.assertEqual(stats['active_instructors'], 1)

    def test_token_refresh_handles_deleted_user_and_blacklisted_token_with_401(self):
        from datetime import timedelta
        from django.conf import settings as django_settings
        from rest_framework_simplejwt.tokens import RefreshToken

        # PostgreSQL bağlantı dayanıklılığı ayarları doğrulanır
        default_db = django_settings.DATABASES['default']
        self.assertTrue(default_db.get('CONN_HEALTH_CHECKS'))
        self.assertGreater(default_db.get('OPTIONS', {}).get('connect_timeout', 0), 0)

        temp_user = CustomUser.objects.create_user(
            username='refresh-test-user',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        rt = RefreshToken.for_user(temp_user)
        rt_str = str(rt)

        # 1. Geçerli refresh -> 200 ve yeni token çifti
        ok_resp = self.client.post('/api/token/refresh/', {'refresh': rt_str}, format='json')
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn('access', ok_resp.data)
        self.assertIn('refresh', ok_resp.data)

        # 2. Rotasyon sonrası kara listeli eski refresh -> 401
        bl_resp = self.client.post('/api/token/refresh/', {'refresh': rt_str}, format='json')
        self.assertEqual(bl_resp.status_code, 401)
        self.assertEqual(bl_resp.data.get('code'), 'token_not_valid')

        # 3. Süresi dolmuş refresh -> 401
        rt_exp = RefreshToken.for_user(temp_user)
        rt_exp.set_exp(lifetime=timedelta(seconds=-10))
        exp_resp = self.client.post('/api/token/refresh/', {'refresh': str(rt_exp)}, format='json')
        self.assertEqual(exp_resp.status_code, 401)

        # 4. Silinmiş kullanıcıya ait refresh -> 500 değil temiz 401
        rt_deleted = RefreshToken.for_user(temp_user)
        rt_deleted_str = str(rt_deleted)
        temp_user.delete()
        del_resp = self.client.post('/api/token/refresh/', {'refresh': rt_deleted_str}, format='json')
        self.assertEqual(del_resp.status_code, 401)
        self.assertEqual(del_resp.data.get('code'), 'token_not_valid')

    def test_duplicate_student_registration_missing_fields_and_default_throttle_flag(self):
        from django.conf import settings as django_settings
        from django.core.cache import cache

        cache.clear()
        self.assertFalse(django_settings.LOAD_TEST_DISABLE_THROTTLE)
        self.assertGreater(len(django_settings.REST_FRAMEWORK.get('DEFAULT_THROTTLE_CLASSES', ())), 0)

        # 1. Zorunlu alan eksikliğinde 400
        missing_resp = self.client.post(
            '/api/accounts/register/student/',
            {'firstName': 'Eksik', 'lastName': 'Aday'},
            format='json',
        )
        self.assertEqual(missing_resp.status_code, 400)

        # 2. İlk geçerli kayıt 201
        payload = {
            'identityNo': '99887766554',
            'firstName': 'Sentetik',
            'lastName': 'Aday',
            'email': 'sentetik.dup@example.com',
            'phone': '05551112233',
            'password': 'StrongPassword123!',
            'language': 'turkce',
            'level': 'A1',
        }
        first_resp = self.client.post('/api/accounts/register/student/', payload, format='json')
        self.assertEqual(first_resp.status_code, 201)

        # 3. Aynı kimlik numarası ile mükerrer kayıt 400
        dup_resp = self.client.post('/api/accounts/register/student/', payload, format='json')
        self.assertEqual(dup_resp.status_code, 400)


class P0AccountsHardeningTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_profile_update_blocks_self_activation_and_tampering_and_validates_files(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        student = CustomUser.objects.create_user(
            username='p0-acc-student',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        student.student_profile.identity_no = 'p0-acc-student'
        student.student_profile.level = 'A1'
        student.student_profile.is_approved = False
        student.student_profile.approval_status = 'BEKLIYOR'
        student.student_profile.save()

        self.client.force_authenticate(student)
        resp = self.client.post(
            '/api/accounts/profile/update/',
            {
                'phone': '05559998877',
                'identity_no': 'HIJACKED',
                'is_approved': True,
                'approval_status': 'ONAYLANDI',
                'level': 'C2',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        student.refresh_from_db()
        student.student_profile.refresh_from_db()
        self.assertEqual(student.student_profile.phone, '05559998877')
        self.assertEqual(student.student_profile.identity_no, 'p0-acc-student')
        self.assertFalse(student.student_profile.is_approved)
        self.assertEqual(student.student_profile.approval_status, 'BEKLIYOR')
        self.assertEqual(student.student_profile.level, 'A1')

        bad_file = self.client.post(
            '/api/accounts/profile/update/',
            {'identity_document': SimpleUploadedFile('payload.exe', b'MZ')},
            format='multipart',
        )
        self.assertEqual(bad_file.status_code, 400)

    def test_student_document_download_permissions(self):
        import shutil
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        temp_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(temp_dir, ignore_errors=True))

        admin = CustomUser.objects.create_user(
            username='p0-doc-admin', password='Password123!', user_type='ADMIN', is_staff=True
        )
        instructor = CustomUser.objects.create_user(
            username='p0-doc-inst', password='Password123!', user_type='INSTRUCTOR'
        )
        student = CustomUser.objects.create_user(
            username='p0-doc-stu1', password='Password123!', user_type='STUDENT'
        )
        other_student = CustomUser.objects.create_user(
            username='p0-doc-stu2', password='Password123!', user_type='STUDENT'
        )

        with override_settings(MEDIA_ROOT=temp_dir):
            student.student_profile.identity_document = SimpleUploadedFile('id.pdf', b'%PDF-1.4-id')
            student.student_profile.save(update_fields=['identity_document'])

            url = f'/api/accounts/documents/{student.id}/identity/'
            self.assertEqual(self.client.get(url).status_code, 401)

            for unauthorized in (instructor, other_student):
                self.client.force_authenticate(unauthorized)
                self.assertEqual(self.client.get(url).status_code, 403)

            for authorized in (student, admin):
                self.client.force_authenticate(authorized)
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200)
                self.assertTrue(b''.join(res.streaming_content).startswith(b'%PDF-1.4-id'))

            # Direct /media/ URL must never expose student documents even when DEBUG=True
            with override_settings(DEBUG=True):
                anon = APIClient()
                self.assertEqual(anon.get(student.student_profile.identity_document.url).status_code, 404)

            # Profile, admin list, and admin detail must return protected download URLs (never /media/)
            self.client.force_authenticate(student)
            prof_resp = self.client.get('/api/accounts/profile/')
            self.assertEqual(prof_resp.status_code, 200)
            self.assertIn(url, prof_resp.data['identity_document_url'])
            self.assertNotIn('/media/', prof_resp.data['identity_document_url'])

            self.client.force_authenticate(admin)
            list_resp = self.client.get('/api/admin-dashboard-bekleyenler/')
            row = next(r for r in list_resp.data['results'] if r['tc'] == student.username)
            self.assertIn(url, row['kimlik_dosyasi_url'])
            self.assertNotIn('/media/', row['kimlik_dosyasi_url'])

            detail_resp = self.client.get(f'/api/basvuru-detay/{student.username}/')
            self.assertEqual(detail_resp.status_code, 200)
            self.assertIn(url, detail_resp.data['basvurular'][0]['kimlik_dosyasi_url'])
            self.assertNotIn('/media/', detail_resp.data['basvurular'][0]['kimlik_dosyasi_url'])

    def test_instructor_login_wrong_password_does_not_leak_deactivation_state(self):
        deactivated = CustomUser.objects.create_user(
            username='p0-inactive-inst',
            password='RightPassword123!',
            user_type='INSTRUCTOR',
            is_active=False,
        )
        deactivated.instructor_profile.sicil_no = 'SICIL-INACT'
        deactivated.instructor_profile.department = 'turkce'
        deactivated.instructor_profile.save()

        wrong_pw = self.client.post(
            '/api/accounts/login/instructor/',
            {'username': 'SICIL-INACT', 'password': 'WrongPassword'},
            format='json',
        )
        self.assertEqual(wrong_pw.status_code, 401)
        self.assertEqual(wrong_pw.data['error'], 'Eğitmen bulunamadı veya kimlik bilgileri hatalı.')

        right_pw = self.client.post(
            '/api/accounts/login/instructor/',
            {'username': 'SICIL-INACT', 'password': 'RightPassword123!'},
            format='json',
        )
        self.assertEqual(right_pw.status_code, 401)
        self.assertIn('pasife alınmıştır', right_pw.data['error'])


class StrictInputAndPasswordPolicyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _base_register_payload(self, **overrides):
        payload = {
            'identityNo': '11122233399',
            'firstName': 'Zeynep',
            'lastName': 'Kaya',
            'email': 'zeynep.policy@example.com',
            'phone': '+905551112233',
            'password': 'Ogrenci123!',
            'language': 'turkce',
            'level': 'A1',
        }
        payload.update(overrides)
        return payload

    def test_student_register_rejects_invalid_tc_identity_numbers(self):
        invalid_identities = [
            '12345',                 # too short (<6)
            'AB12',                  # too short (<6)
            'A12345678901234567890', # too long (21 chars >20)
            '12345-67890',           # hyphen
            'U12345!@',              # special symbols
            'AB 12345',              # space inside
        ]
        for bad_id in invalid_identities:
            resp = self.client.post(
                '/api/accounts/register/student/',
                self._base_register_payload(identityNo=bad_id),
                format='json',
            )
            self.assertEqual(resp.status_code, 400, f'Expected 400 for identity={bad_id!r}, got {resp.status_code}')

    def test_student_register_accepts_valid_passport_numbers(self):
        passport_cases = [
            ('U12345678', 'U12345678', 'pass1@example.com'),
            ('tr987654', 'TR987654', 'pass2@example.com'),
            ('DE998877665544', 'DE998877665544', 'pass3@example.com'),
        ]
        for raw_passport, expected_saved, email in passport_cases:
            resp = self.client.post(
                '/api/accounts/register/student/',
                self._base_register_payload(identityNo=raw_passport, email=email),
                format='json',
            )
            self.assertEqual(
                resp.status_code,
                201,
                f'Expected 201 for passport={raw_passport!r}, got {resp.status_code}: {resp.data}',
            )
            created_user = CustomUser.objects.select_related('student_profile').get(username=expected_saved)
            self.assertEqual(created_user.student_profile.identity_no, expected_saved)

    def test_admin_dashboard_exams_solved_today_counts_static_assignments_in_local_timezone(self):
        from datetime import datetime, timedelta, timezone as dt_timezone
        from django.utils import timezone
        from api.models import Seviye
        from exams.models import LevelExam, StudentExamAssignment, StudentExamSession

        admin = CustomUser.objects.create_user(
            username='stats-admin-tz',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
            is_active=True,
        )
        student = CustomUser.objects.create_user(
            username='55544433322',
            password='StudentPassword123!',
            user_type='STUDENT',
            is_active=True,
        )
        level_a1, _ = Seviye.objects.get_or_create(ad='A1')
        exam = LevelExam.objects.create(
            title='Bugün Çözülen Test',
            exam_type='GRAMMAR',
            language='turkce',
            level=level_a1,
            is_published=True,
        )

        # Bugün tamamlanmış 2 statik atama (sayılmalı)
        now = timezone.now()
        StudentExamAssignment.objects.create(
            student=student, exam=exam, status='TAMAMLANDI', achieved_score=85, completed_at=now
        )
        StudentExamAssignment.objects.create(
            student=student, exam=exam, status='TAMAMLANDI', achieved_score=90, completed_at=now
        )
        # Dün tamamlanmış 1 statik atama ve bekleyen 1 atama (sayılmamalı)
        StudentExamAssignment.objects.create(
            student=student,
            exam=exam,
            status='TAMAMLANDI',
            achieved_score=75,
            completed_at=now - timedelta(days=2),
        )
        StudentExamAssignment.objects.create(
            student=student, exam=exam, status='BEKLIYOR'
        )
        # Eski StudentExamSession kaydı (sayılmamalı)
        StudentExamSession.objects.create(
            student=student, exam=exam, current_level=level_a1, is_completed=True
        )

        self.client.force_authenticate(admin)
        resp = self.client.get('/api/admin/dashboard-stats/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['exams_solved_today'], 2)

        # Türkçe tarih formatlama: UTC 21:30 -> Europe/Istanbul ertesi gün 00:30 ve Türkçe ay adı
        from tomer_core.datetime_utils import (
            format_tr_date,
            format_tr_date_verbose,
            format_tr_datetime,
            format_tr_datetime_verbose,
        )
        utc_dt = datetime(2026, 12, 8, 21, 30, tzinfo=dt_timezone.utc)
        self.assertEqual(format_tr_date(utc_dt), '09.12.2026')
        self.assertEqual(format_tr_datetime(utc_dt), '09.12.2026 00:30')
        self.assertEqual(format_tr_date_verbose(utc_dt), '09 Aralık 2026')
        self.assertEqual(format_tr_datetime_verbose(utc_dt), '09 Aralık 2026 - 00:30')

    def test_student_register_rejects_invalid_phone_numbers(self):
        invalid_phones = [
            '0555abc1234',       # contains letters
            'telefon12345',      # letters
            '0555@123456',       # disallowed symbol
            '055512345',         # 9 digits (<10)
            '1234567890123456',  # 16 digits (>15)
        ]
        for idx, bad_phone in enumerate(invalid_phones):
            resp = self.client.post(
                '/api/accounts/register/student/',
                self._base_register_payload(
                    identityNo=f'2223334445{idx}',
                    email=f'badphone{idx}@example.com',
                    phone=bad_phone,
                ),
                format='json',
            )
            self.assertEqual(resp.status_code, 400, f'Expected 400 for phone={bad_phone!r}, got {resp.status_code}')

    def test_student_register_enforces_standard_password_policy(self):
        weak_passwords = [
            'Ab1!567',            # 7 chars (<8)
            'A' * 62 + 'b1!',     # 65 chars (>64)
            'abcdef1!',           # missing uppercase
            'ABCDEF1!',           # missing lowercase
            'Abcdefg!',           # missing digit
            'Abcdefg1',           # missing special character
        ]
        for idx, bad_pw in enumerate(weak_passwords):
            resp = self.client.post(
                '/api/accounts/register/student/',
                self._base_register_payload(
                    identityNo=f'3334445556{idx}',
                    email=f'weakpw{idx}@example.com',
                    password=bad_pw,
                ),
                format='json',
            )
            self.assertEqual(resp.status_code, 400, f'Expected 400 for password={bad_pw!r}, got {resp.status_code}')

    def test_student_register_accepts_compliant_tc_phone_and_password(self):
        resp = self.client.post(
            '/api/accounts/register/student/',
            self._base_register_payload(),
            format='json',
        )
        self.assertEqual(resp.status_code, 201)

    def test_force_password_change_enforces_standard_password_policy(self):
        instructor = CustomUser.objects.create_user(
            username='policy-inst-01',
            password='Egitmen123!',
            user_type='INSTRUCTOR',
            is_active=True,
            must_change_password=True,
        )
        self.client.force_authenticate(instructor)

        weak_passwords = [
            'Ab1!567',            # <8 chars
            'A' * 62 + 'b1!',     # >64 chars
            'abcdef1!',           # no uppercase
            'ABCDEF1!',           # no lowercase
            'Abcdefg!',           # no digit
            'Abcdefg1',           # no special char
        ]
        for bad_pw in weak_passwords:
            resp = self.client.post(
                '/api/accounts/instructor/change-password/',
                {'new_password': bad_pw},
                format='json',
            )
            self.assertEqual(resp.status_code, 400, f'Expected 400 for password={bad_pw!r}, got {resp.status_code}')

        ok_resp = self.client.post(
            '/api/accounts/instructor/change-password/',
            {'new_password': 'Egitmen123!'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 200)
        instructor.refresh_from_db()
        self.assertFalse(instructor.must_change_password)

    def test_profile_update_rejects_phone_with_letters(self):
        student = CustomUser.objects.create_user(
            username='policy-prof-stu',
            password='Ogrenci123!',
            user_type='STUDENT',
            is_active=True,
        )
        self.client.force_authenticate(student)
        bad_resp = self.client.post(
            '/api/accounts/profile/update/',
            {'phone': '0555abc1234'},
            format='json',
        )
        self.assertEqual(bad_resp.status_code, 400)


class P1AcceptanceAndHardDeleteRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = CustomUser.objects.create_user(
            username='p1-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )

    def test_p1_1_logout_blacklists_refresh_token_and_blocks_refresh(self):
        student = CustomUser.objects.create_user(
            username='11122233344',
            password='OgrenciPassword1!',
            first_name='Ayse',
            last_name='Demir',
            user_type='STUDENT',
            is_active=True,
        )
        student.student_profile.approval_status = 'ONAYLANDI'
        student.student_profile.is_approved = True
        student.student_profile.save()

        other_student = CustomUser.objects.create_user(
            username='22233344455',
            password='OgrenciPassword1!',
            user_type='STUDENT',
            is_active=True,
        )
        other_student.student_profile.approval_status = 'ONAYLANDI'
        other_student.student_profile.is_approved = True
        other_student.student_profile.save()

        login_resp = self.client.post(
            '/api/accounts/login/student/',
            {'tc_pasaport_no': student.username, 'password': 'OgrenciPassword1!'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200)
        access_token = login_resp.data['access']
        refresh_token = login_resp.data['refresh']

        # Başka kullanıcının refresh token'ını iptal edemez (403)
        other_client = APIClient()
        other_client.force_authenticate(other_student)
        cross_logout = other_client.post(
            '/api/accounts/logout/',
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(cross_logout.status_code, 403)

        # Kendi refresh token'ı ile çıkış -> 200
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        logout_resp = self.client.post(
            '/api/accounts/logout/',
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(logout_resp.status_code, 200)

        # Aynı refresh token ile /api/token/refresh/ denemesi -> 401
        refresh_resp = APIClient().post(
            '/api/token/refresh/',
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(refresh_resp.status_code, 401)

    def test_p1_2_must_change_password_locks_api_and_unlocks_after_change(self):
        instructor = CustomUser.objects.create_user(
            username='p1-locked-inst',
            email='locked.inst@ozal.edu.tr',
            password='TempPassword123!',
            first_name='Kilitli',
            last_name='Egitmen',
            user_type='INSTRUCTOR',
            is_active=True,
            is_first_login=True,
            must_change_password=True,
        )
        instructor.instructor_profile.department = 'turkce'
        instructor.instructor_profile.save()

        self.client.force_authenticate(instructor)

        # /api/accounts/me/ erişilebilir ve must_change_password=True döner
        me_resp = self.client.get('/api/accounts/me/')
        self.assertEqual(me_resp.status_code, 200)
        self.assertTrue(me_resp.data['must_change_password'])
        self.assertTrue(me_resp.data['user']['must_change_password'])

        # Diğer API uçları 403 ile kilitlidir
        for locked_url in (
            '/api/instructor-dashboard-summary/',
            '/api/exams/admin/list/',
            '/api/education/instructor/students/',
        ):
            with self.subTest(url=locked_url):
                resp = self.client.get(locked_url)
                self.assertEqual(resp.status_code, 403)

        # Şifre değiştirme ucu erişilebilir ve kilidi açar
        change_resp = self.client.post(
            '/api/accounts/instructor/change-password/',
            {'new_password': 'YeniGucluSifre123!'},
            format='json',
        )
        self.assertEqual(change_resp.status_code, 200)
        self.assertFalse(change_resp.data['must_change_password'])

        me_after = self.client.get('/api/accounts/me/')
        self.assertEqual(me_after.status_code, 200)
        self.assertFalse(me_after.data['must_change_password'])

        # Kilit kalktıktan sonra eğitmen uçları 200 döner
        self.assertEqual(self.client.get('/api/instructor-dashboard-summary/').status_code, 200)
        self.assertEqual(self.client.get('/api/exams/admin/list/').status_code, 200)

    def test_p1_3_student_registration_supports_c2_canonical_language_and_pending_message(self):
        resp = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Cem',
                'lastName': 'Kaya',
                'identityNo': '98765432101',
                'email': 'cem.kaya@example.com',
                'phone': '05321234567',
                'password': 'StrongPassword123!',
                'language': 'Almanca',
                'level': 'C2',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, 201)
        self.assertIn('yönetici onayından sonra', resp.data['message'].lower())
        self.assertNotIn('şimdi giriş yapabilirsiniz', resp.data['message'].lower())

        user = CustomUser.objects.select_related('student_profile').get(username='98765432101')
        self.assertFalse(user.is_active)
        self.assertEqual(user.student_profile.language, 'almanca')
        self.assertEqual(user.student_profile.level, 'C2')
        self.assertEqual(user.student_profile.approval_status, 'BEKLIYOR')

        bad_level = self.client.post(
            '/api/accounts/register/student/',
            {
                'firstName': 'Bad',
                'lastName': 'Level',
                'identityNo': '98765432102',
                'password': 'StrongPassword123!',
                'language': 'turkce',
                'level': 'C9',
            },
            format='json',
        )
        self.assertEqual(bad_level.status_code, 400)

    def test_item_10_hard_delete_student_and_instructor_purges_all_records_and_files(self):
        import os
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from accounts.models import StudentProfile
        from analytics.models import ExperimentEventLog
        from api.models import Aday, Seviye
        from communications.models import Announcement
        from education.models import (
            CourseMaterial,
            InstructorTask,
            LiveClass,
            MaterialCategory,
            StudentCertificate,
            StudentNote,
        )
        from exams.models import (
            LevelExam,
            Question,
            StudentAnswer,
            StudentExamAssignment,
            StudentExamResult,
            StudentExamSession,
            StudentLevelEvaluation,
            StudentWritingSubmission,
        )

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                level_b1, _ = Seviye.objects.get_or_create(ad='B1')
                inst = CustomUser.objects.create_user(
                    username='hd-inst-1',
                    email='hd.inst@ozal.edu.tr',
                    password='StrongPassword123!',
                    user_type='INSTRUCTOR',
                    is_active=True,
                )
                inst.instructor_profile.department = 'ingilizce'
                inst.instructor_profile.save()

                stu = CustomUser.objects.create_user(
                    username='88877766655',
                    email='hd.stu@example.com',
                    password='StrongPassword123!',
                    user_type='STUDENT',
                    is_active=True,
                )
                stu.student_profile.language = 'ingilizce'
                stu.student_profile.level = 'B1'
                stu.student_profile.identity_no = '88877766655'
                stu.student_profile.approval_status = 'ONAYLANDI'
                stu.student_profile.is_approved = True
                stu.student_profile.identity_document = SimpleUploadedFile(
                    'stu_id.pdf', b'%PDF-1.4-id'
                )
                stu.student_profile.discount_document = SimpleUploadedFile(
                    'stu_disc.pdf', b'%PDF-1.4-disc'
                )
                stu.student_profile.save()
                id_doc_path = stu.student_profile.identity_document.path
                disc_doc_path = stu.student_profile.discount_document.path

                exam = LevelExam.objects.create(
                    title='HD Test Exam',
                    exam_type='GRAMMAR',
                    language='ingilizce',
                    level=level_b1,
                    is_published=True,
                )
                q = Question.objects.create(
                    level=level_b1,
                    language='ingilizce',
                    question_type='GRAMMAR',
                    text='Q?',
                    option_a='A',
                    option_b='B',
                    correct_answer='A',
                )
                exam.questions.add(q)

                StudentExamAssignment.objects.create(
                    student=stu, exam=exam, assigned_by=inst, status='TAMAMLANDI', achieved_score=80
                )
                StudentExamSession.objects.create(student=stu, exam=exam, current_level=level_b1)
                StudentExamResult.objects.create(user=stu, exam=exam, score=80, is_passed=True)
                StudentAnswer.objects.create(student=stu, exam=exam, question=q, selected_option='A', is_correct=True)
                StudentWritingSubmission.objects.create(student=stu, exam=exam, question=q, user_text='essay')
                StudentLevelEvaluation.objects.create(
                    student=stu,
                    instructor=inst,
                    evaluated_level='B1',
                    average_score=85,
                    is_passed=True,
                    assigned_new_level='B2',
                )
                cat = MaterialCategory.objects.create(name='HD Cat', icon_type='pdf')
                shared_mat = CourseMaterial.objects.create(
                    title='Shared Course PDF',
                    category=cat,
                    language='ingilizce',
                    level='B1',
                    file=SimpleUploadedFile('shared.pdf', b'%PDF-1.4-shared'),
                    uploaded_by=inst,
                )
                StudentNote.objects.create(student=stu, material=shared_mat, note_text='My note')
                task = InstructorTask.objects.create(
                    instructor=inst,
                    student=stu,
                    title='Task 1',
                    task_type='okuma',
                    file=SimpleUploadedFile('task1.pdf', b'%PDF-1.4-task'),
                )
                task_file_path = task.file.path
                cert = StudentCertificate.objects.create(
                    student=stu,
                    instructor=inst,
                    level='B1',
                    certificate_file=SimpleUploadedFile('cert.pdf', b'%PDF-1.4-cert'),
                )
                cert_file_path = cert.certificate_file.path
                Announcement.objects.create(
                    instructor=inst,
                    target_student=stu.student_profile,
                    title='Personal',
                    content='Hello',
                )
                LiveClass.objects.create(
                    instructor=inst,
                    meet_link='https://meet.google.com/hd-test',
                    is_active=True,
                )
                ExperimentEventLog.objects.create(
                    action_type='EXAM_SUBMIT',
                    task_code='G2',
                    actor=stu,
                    target_type='Student',
                    target_id=str(stu.id),
                )
                Aday.objects.create(
                    tc_pasaport_no='88877766655',
                    ad='Test',
                    soyad='Stu',
                    telefon1='05551112233',
                    eposta='hd.stu@example.com',
                )

                for path in (id_doc_path, disc_doc_path, task_file_path, cert_file_path):
                    self.assertTrue(os.path.exists(path))

                self.client.force_authenticate(self.admin)
                with self.captureOnCommitCallbacks(execute=True):
                    del_stu_resp = self.client.delete(f'/api/accounts/student/{stu.id}/')
                self.assertEqual(del_stu_resp.status_code, 204)

                # Öğrenciye ait tüm kayıtlar ve dosyalar silinmiş olmalı
                self.assertFalse(CustomUser.objects.filter(id=stu.id).exists())
                self.assertFalse(StudentProfile.objects.filter(user_id=stu.id).exists())
                self.assertFalse(StudentExamAssignment.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentExamSession.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentExamResult.objects.filter(user_id=stu.id).exists())
                self.assertFalse(StudentAnswer.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentWritingSubmission.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentLevelEvaluation.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentCertificate.objects.filter(student_id=stu.id).exists())
                self.assertFalse(InstructorTask.objects.filter(student_id=stu.id).exists())
                self.assertFalse(StudentNote.objects.filter(student_id=stu.id).exists())
                self.assertFalse(Announcement.objects.filter(title='Personal').exists())
                self.assertFalse(ExperimentEventLog.objects.filter(actor_id=stu.id).exists())
                self.assertFalse(Aday.objects.filter(tc_pasaport_no='88877766655').exists())
                for path in (id_doc_path, disc_doc_path, task_file_path, cert_file_path):
                    self.assertFalse(os.path.exists(path), f'File should have been purged: {path}')

                # Şimdi ilişkili kaydı bulunan eğitmeni de kalıcı sil (PROTECT kayıt ekleyerek test et)
                stu2 = CustomUser.objects.create_user(
                    username='77766655544',
                    password='StrongPassword123!',
                    user_type='STUDENT',
                    is_active=True,
                )
                cert2 = StudentCertificate.objects.create(
                    student=stu2,
                    instructor=inst,
                    level='A1',
                    certificate_file=SimpleUploadedFile('cert2.pdf', b'%PDF-1.4-cert2'),
                )
                cert2_path = cert2.certificate_file.path
                StudentLevelEvaluation.objects.create(
                    student=stu2,
                    instructor=inst,
                    evaluated_level='A1',
                    average_score=90,
                    is_passed=True,
                    assigned_new_level='A2',
                )
                Announcement.objects.create(instructor=inst, title='Inst Ann', content='Body')

                with self.captureOnCommitCallbacks(execute=True):
                    del_inst_resp = self.client.delete(f'/api/accounts/instructor/{inst.id}/?hard=true')
                self.assertEqual(del_inst_resp.status_code, 204)

                self.assertFalse(CustomUser.objects.filter(id=inst.id).exists())
                self.assertFalse(LiveClass.objects.filter(instructor_id=inst.id).exists())
                self.assertFalse(Announcement.objects.filter(title='Inst Ann').exists())
                self.assertFalse(StudentCertificate.objects.filter(id=cert2.id).exists())
                self.assertFalse(StudentLevelEvaluation.objects.filter(instructor_id=inst.id).exists())
                self.assertFalse(os.path.exists(cert2_path))

                # Ortak ders materyali korunur, sadece uploaded_by=None olur
                shared_mat.refresh_from_db()
                self.assertIsNone(shared_mat.uploaded_by)


class P2InstructorResetPasswordAndSignalOptimizationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = CustomUser.objects.create_user(
            username='p2-reset-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
            is_active=True,
        )
        self.instructor = CustomUser.objects.create_user(
            username='p2-reset-inst',
            email='p2.reset.inst@ozal.edu.tr',
            password='OldPassword123!',
            first_name='Mert',
            last_name='Kaya',
            user_type='INSTRUCTOR',
            is_active=True,
            is_first_login=False,
            must_change_password=False,
        )
        self.instructor.instructor_profile.sicil_no = 'P2-SICIL-01'
        self.instructor.instructor_profile.department = 'turkce'
        self.instructor.instructor_profile.save()

        self.student = CustomUser.objects.create_user(
            username='p2-reset-stu',
            password='StudentPassword123!',
            user_type='STUDENT',
            is_active=True,
        )

    def test_p2_admin_can_reset_instructor_password_with_must_change_flag(self):
        # Eğitmen ve öğrenci erişemez (403)
        for non_admin in (self.instructor, self.student):
            self.client.force_authenticate(non_admin)
            denied = self.client.post(f'/api/accounts/instructor/{self.instructor.id}/reset-password/')
            self.assertEqual(denied.status_code, 403)

        # Admin tek seferlik geçici şifre üretebilir
        self.client.force_authenticate(self.admin)
        resp = self.client.post(f'/api/accounts/instructor/{self.instructor.id}/reset-password/')
        self.assertEqual(resp.status_code, 200)
        temp_pw = resp.data['temporary_password']
        self.assertGreaterEqual(len(temp_pw), 12)
        self.assertTrue(resp.data['must_change_password'])

        self.instructor.refresh_from_db()
        self.assertTrue(self.instructor.must_change_password)
        self.assertTrue(self.instructor.is_first_login)
        self.assertFalse(self.instructor.check_password('OldPassword123!'))
        self.assertTrue(self.instructor.check_password(temp_pw))

        # Geçici şifre ile giriş -> must_change_password=True döner
        anon_client = APIClient()
        login_resp = anon_client.post(
            '/api/accounts/login/instructor/',
            {'username': 'P2-SICIL-01', 'password': temp_pw},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertTrue(login_resp.data['must_change_password'])

    def test_p2_last_login_update_does_not_write_to_profile_tables(self):
        from django.contrib.auth.models import update_last_login

        # update_last_login yalnızca CustomUser.last_login alanını tek UPDATE ile günceller
        with self.assertNumQueries(1):
            update_last_login(None, user=self.student)

        with self.assertNumQueries(1):
            update_last_login(None, user=self.instructor)



