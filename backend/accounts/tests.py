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

        # 5. İlişkili kayıt varken ?hard=true güvenli şekilde pasife alır (silmez)
        Announcement.objects.create(instructor=created_user, title='Duyuru', content='Metin')
        protected_delete = self.client.delete(f'/api/accounts/instructor/{instructor_id}/?hard=true')
        self.assertEqual(protected_delete.status_code, 200)
        self.assertTrue(CustomUser.objects.filter(id=instructor_id, is_active=False).exists())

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

        # 7. ExperimentEventLog doğrulaması
        for action in (
            'ADMIN_INSTRUCTOR_CREATE',
            'ADMIN_INSTRUCTOR_UPDATE',
            'ADMIN_INSTRUCTOR_DEACTIVATE',
            'ADMIN_INSTRUCTOR_DELETE',
        ):
            with self.subTest(action=action):
                self.assertTrue(
                    ExperimentEventLog.objects.filter(action_type=action, actor=self.admin).exists()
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
