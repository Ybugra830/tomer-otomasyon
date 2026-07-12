from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import CustomUser
from api.models import Seviye
from .models import LevelExam, Question, StudentAnswer, StudentExamAssignment


class ExamSecurityAndCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level = Seviye.objects.create(ad='A1')
        cls.english_exam = LevelExam.objects.create(
            title='English Exam', language='ingilizce', level=cls.level,
        )
        cls.german_exam = LevelExam.objects.create(
            title='German Exam', language='almanca', level=cls.level,
        )
        cls.english_question = Question.objects.create(
            level=cls.level,
            language='ingilizce',
            text='Correct option?',
            option_a='Yes',
            option_b='No',
            correct_answer='A',
        )
        cls.english_exam.questions.add(cls.english_question)

        cls.instructor = CustomUser.objects.create_user(
            username='english-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        cls.instructor.instructor_profile.department = 'ingilizce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.unassigned_instructor = CustomUser.objects.create_user(
            username='other-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        cls.unassigned_instructor.instructor_profile.department = 'diger'
        cls.unassigned_instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='student',
            password='test-pass',
            user_type='STUDENT',
        )

    def setUp(self):
        self.client = APIClient()

    def test_instructor_lists_only_own_branch_exams(self):
        self.client.force_authenticate(self.instructor)

        response = self.client.get('/api/exams/admin/list/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual([exam['id'] for exam in response.data], [self.english_exam.id])

    def test_instructor_without_branch_is_forbidden(self):
        self.client.force_authenticate(self.unassigned_instructor)

        list_response = self.client.get('/api/exams/admin/list/')
        assign_response = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [self.english_exam.id]},
            format='json',
        )

        self.assertEqual(list_response.status_code, 403)
        self.assertEqual(assign_response.status_code, 403)
        self.assertFalse(StudentExamAssignment.objects.exists())

    def test_instructor_cannot_assign_another_branch_exam(self):
        self.client.force_authenticate(self.instructor)

        response = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [self.german_exam.id]},
            format='json',
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(StudentExamAssignment.objects.exists())

    def test_static_submission_completes_assignment_and_removes_dashboard_item(self):
        assignment = StudentExamAssignment.objects.create(
            student=self.student,
            exam=self.english_exam,
            assigned_by=self.instructor,
            status='BEKLIYOR',
        )
        self.client.force_authenticate(self.student)

        response = self.client.post(
            f'/api/exams/submit-static-exam/{self.english_exam.id}/',
            {'answers': [{'question_id': self.english_question.id, 'selected_option': 'A'}]},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['score'], 100.0)
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, 'TAMAMLANDI')
        self.assertEqual(assignment.achieved_score, 100.0)
        self.assertEqual(StudentAnswer.objects.filter(student=self.student).count(), 1)

        dashboard_response = self.client.get('/api/exams/student/available-exams/')
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertEqual(dashboard_response.data, [])

    def test_submission_without_active_assignment_rolls_back_answers(self):
        self.client.force_authenticate(self.student)

        response = self.client.post(
            f'/api/exams/submit-static-exam/{self.english_exam.id}/',
            {'answers': [{'question_id': self.english_question.id, 'selected_option': 'A'}]},
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(StudentAnswer.objects.filter(student=self.student).exists())

    def test_invalid_exam_does_not_fallback(self):
        self.client.force_authenticate(self.student)

        response = self.client.post(
            '/api/exams/submit-static-exam/999999/',
            {'answers': []},
            format='json',
        )

        self.assertEqual(response.status_code, 404)
