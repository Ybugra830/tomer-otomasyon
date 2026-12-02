import os
import queue
import threading

from locust import HttpUser, between, task


LOADTEST_COUNT = int(os.getenv('LOADTEST_USER_COUNT', '120'))
LOADTEST_PASSWORD = os.getenv('LOADTEST_PASSWORD', 'LoadTest2026!')

_user_pool = queue.Queue()
for _idx in range(1, LOADTEST_COUNT + 1):
    _user_pool.put(f'loadtest_{_idx:03d}')
_pool_lock = threading.Lock()
_fallback_counter = 0


def _acquire_username():
    global _fallback_counter
    try:
        return _user_pool.get_nowait()
    except queue.Empty:
        with _pool_lock:
            _fallback_counter = (_fallback_counter % LOADTEST_COUNT) + 1
            return f'loadtest_{_fallback_counter:03d}'


def _release_username(username):
    if username:
        _user_pool.put(username)


class TomerStudentUser(HttpUser):
    """
    100-120 eşzamanlı sanal öğrencinin gerçekçi TÖMER portal kullanım akışı:
    login -> me -> available-exams -> get-exam-questions -> submit-exam
    -> evaluations / materials / announcements.
    """

    wait_time = between(1.0, 2.5)

    def on_start(self):
        self.username = _acquire_username()
        self.auth_headers = {}
        self.exam_submitted = False
        self.cached_exam_id = None
        self.cached_assignment_id = None

        with self.client.post(
            '/api/accounts/login/student/',
            json={
                'tc_pasaport_no': self.username,
                'password': LOADTEST_PASSWORD,
            },
            name='/api/accounts/login/student/',
            catch_response=True,
        ) as resp:
            if resp.status_code == 200:
                access = resp.json().get('access')
                if access:
                    self.auth_headers = {'Authorization': f'Bearer {access}'}
                    resp.success()
                else:
                    resp.failure('Access token missing in login response')
            else:
                resp.failure(f'Login failed ({resp.status_code}): {resp.text[:120]}')

    def on_stop(self):
        _release_username(getattr(self, 'username', None))

    @task(3)
    def view_profile_me(self):
        if not self.auth_headers:
            return
        self.client.get(
            '/api/accounts/me/',
            headers=self.auth_headers,
            name='/api/accounts/me/',
        )

    @task(3)
    def list_available_exams(self):
        if not self.auth_headers:
            return
        with self.client.get(
            '/api/exams/student/available-exams/',
            headers=self.auth_headers,
            name='/api/exams/student/available-exams/',
            catch_response=True,
        ) as resp:
            if resp.status_code == 200:
                items = resp.json()
                if isinstance(items, list) and items:
                    first_item = items[0]
                    self.cached_assignment_id = first_item.get('id')
                    exam_obj = first_item.get('exam') or {}
                    self.cached_exam_id = exam_obj.get('id')
                resp.success()
            else:
                resp.failure(f'available-exams failed ({resp.status_code})')

    @task(2)
    def take_and_submit_exam_or_view_evaluations(self):
        if not self.auth_headers:
            return

        if not self.exam_submitted and self.cached_exam_id and self.cached_assignment_id:
            exam_id = self.cached_exam_id
            assignment_id = self.cached_assignment_id

            questions = []
            with self.client.get(
                f'/api/exams/student/get-exam-questions/{exam_id}/',
                headers=self.auth_headers,
                name='/api/exams/student/get-exam-questions/[exam_id]/',
                catch_response=True,
            ) as q_resp:
                if q_resp.status_code == 200:
                    questions = q_resp.json().get('questions', [])
                    q_resp.success()
                else:
                    q_resp.failure(f'get-exam-questions failed ({q_resp.status_code})')
                    return

            answers_payload = [
                {'question_id': q['id'], 'selected_option': 'A'}
                for q in questions
                if isinstance(q, dict) and q.get('id')
            ]
            if answers_payload:
                with self.client.post(
                    f'/api/exams/submit-static-exam/{exam_id}/{assignment_id}/',
                    json={'answers': answers_payload},
                    headers=self.auth_headers,
                    name='/api/exams/submit-static-exam/[exam_id]/[assignment_id]/',
                    catch_response=True,
                ) as s_resp:
                    if s_resp.status_code == 200:
                        self.exam_submitted = True
                        self.cached_exam_id = None
                        self.cached_assignment_id = None
                        s_resp.success()
                    else:
                        s_resp.failure(f'submit-static-exam failed ({s_resp.status_code}): {s_resp.text[:120]}')
            return

        # Sınavını tamamlamış öğrenciler değerlendirme/sonuç listesini görüntüler
        self.client.get(
            '/api/exams/student/evaluations/',
            headers=self.auth_headers,
            name='/api/exams/student/evaluations/',
        )

    @task(2)
    def view_materials(self):
        if not self.auth_headers:
            return
        self.client.get(
            '/api/education/materials/',
            headers=self.auth_headers,
            name='/api/education/materials/',
        )

    @task(2)
    def view_announcements(self):
        if not self.auth_headers:
            return
        self.client.get(
            '/api/communications/student/announcements/',
            headers=self.auth_headers,
            name='/api/communications/student/announcements/',
        )
