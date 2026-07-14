from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch

from accounts.models import CustomUser
from api.models import Seviye
from .models import (
    LevelExam,
    Question,
    StudentAnswer,
    StudentExamAssignment,
    StudentLevelEvaluation,
)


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
        cls.german_question = Question.objects.create(
            level=cls.level,
            language='almanca',
            text='German question',
            option_a='Ja',
            option_b='Nein',
            option_c='Vielleicht',
            option_d='Andere',
            correct_answer='A',
        )
        cls.german_exam.questions.add(cls.german_question)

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
        self.assertIn('no-store', response['Cache-Control'])

    def test_question_pool_ignores_client_language_and_enforces_instructor_branch(self):
        self.client.force_authenticate(self.instructor)

        response = self.client.get('/api/exams/admin/questions/?language=almanca')

        self.assertEqual(response.status_code, 200)
        self.assertEqual([question['id'] for question in response.data], [self.english_question.id])

    def test_instructor_question_creation_overrides_client_language(self):
        self.client.force_authenticate(self.instructor)

        response = self.client.post(
            '/api/exams/admin/questions/',
            {
                'level': 'A1',
                'language': 'almanca',
                'text': 'Instructor branch question',
                'question_type': 'GRAMMAR',
                'option_a': 'A',
                'option_b': 'B',
                'option_c': 'C',
                'option_d': 'D',
                'correct_answer': 'A',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        created_question = Question.objects.get(id=response.data['question_id'])
        self.assertEqual(created_question.language, 'ingilizce')

    def test_student_cannot_read_or_create_admin_questions(self):
        self.client.force_authenticate(self.student)

        get_response = self.client.get('/api/exams/admin/questions/')
        post_response = self.client.post(
            '/api/exams/admin/questions/',
            {'level': 'A1', 'text': 'Unauthorized question'},
            format='json',
        )

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)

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
        self.assertIn('no-store', dashboard_response['Cache-Control'])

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

    def test_static_submission_groups_mixed_exam_answers_in_module_order(self):
        mixed_exam = LevelExam.objects.create(
            title='Mixed Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level,
        )
        questions = {}
        for module in ('GRAMMAR', 'READING', 'LISTENING', 'WRITING'):
            questions[module] = Question.objects.create(
                level=self.level,
                language='ingilizce',
                question_type=module,
                text=f'{module} question',
                option_a='A',
                option_b='B',
                correct_answer=None if module == 'WRITING' else 'A',
            )
        mixed_exam.questions.add(*questions.values())
        StudentExamAssignment.objects.create(
            student=self.student,
            exam=mixed_exam,
            assigned_by=self.instructor,
            status='BEKLIYOR',
        )
        self.client.force_authenticate(self.student)
        payload = [
            {'question_id': questions['WRITING'].id, 'selected_option': 'Essay'},
            {'question_id': questions['LISTENING'].id, 'selected_option': 'A'},
            {'question_id': questions['READING'].id, 'selected_option': 'A'},
            {'question_id': questions['GRAMMAR'].id, 'selected_option': 'A'},
        ]

        with self.assertLogs('exams.views', level='INFO') as captured_logs:
            response = self.client.post(
                f'/api/exams/submit-static-exam/{mixed_exam.id}/',
                {'answers': payload},
                format='json',
            )

        self.assertEqual(response.status_code, 200)
        saved_modules = list(
            StudentAnswer.objects.filter(student=self.student, exam=mixed_exam)
            .order_by('id')
            .values_list('question__question_type', flat=True)
        )
        self.assertEqual(saved_modules, ['GRAMMAR', 'READING', 'LISTENING', 'WRITING'])
        module_logs = [message for message in captured_logs.output if 'answer=' in message]
        self.assertEqual(
            [next(module for module in ('GRAMMAR', 'READING', 'LISTENING', 'WRITING') if f'[{module}]' in message) for message in module_logs],
            ['GRAMMAR', 'READING', 'LISTENING', 'WRITING'],
        )

    def test_invalid_question_rolls_back_all_grouped_answers(self):
        assignment = StudentExamAssignment.objects.create(
            student=self.student,
            exam=self.english_exam,
            assigned_by=self.instructor,
            status='BEKLIYOR',
        )
        self.client.force_authenticate(self.student)

        response = self.client.post(
            f'/api/exams/submit-static-exam/{self.english_exam.id}/',
            {
                'answers': [
                    {'question_id': self.english_question.id, 'selected_option': 'A'},
                    {'question_id': 999999, 'selected_option': 'A'},
                ],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(StudentAnswer.objects.filter(student=self.student).exists())
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, 'BEKLIYOR')


class StudentLevelEvaluationApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level = Seviye.objects.create(ad='B1')
        cls.student = CustomUser.objects.create_user(
            username='evaluation-student',
            password='test-pass',
            user_type='STUDENT',
            first_name='Evaluation',
            last_name='Student',
        )
        cls.student.student_profile.language = 'İngilizce'
        cls.student.student_profile.level = 'B1'
        cls.student.student_profile.save(update_fields=['language', 'level'])

        cls.instructor = CustomUser.objects.create_user(
            username='evaluation-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        cls.instructor.instructor_profile.department = 'ingilizce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.german_instructor = CustomUser.objects.create_user(
            username='german-evaluation-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        cls.german_instructor.instructor_profile.department = 'almanca'
        cls.german_instructor.instructor_profile.save(update_fields=['department'])

        cls.exams = {}
        for module in ('GRAMMAR', 'READING', 'LISTENING', 'WRITING'):
            exam = LevelExam.objects.create(
                title=f'B1 {module}',
                exam_type=module,
                language='ingilizce',
                level=cls.level,
            )
            question = Question.objects.create(
                level=cls.level,
                language='ingilizce',
                question_type=module,
                text=f'{module} evaluation question',
                option_a='A',
                option_b='B',
                correct_answer=None if module == 'WRITING' else 'A',
            )
            exam.questions.add(question)
            cls.exams[module] = (exam, question)

    def setUp(self):
        self.client = APIClient()

    def _create_completed_assignments(self):
        scores = {'GRAMMAR': 82.5, 'READING': 75.0, 'LISTENING': 90.0}
        assignments = {}
        for module, (exam, question) in self.exams.items():
            assignment = StudentExamAssignment.objects.create(
                student=self.student,
                exam=exam,
                assigned_by=self.instructor,
                status='TAMAMLANDI',
                achieved_score=scores.get(module),
            )
            assignments[module] = assignment
            if module == 'WRITING':
                StudentAnswer.objects.create(
                    student=self.student,
                    exam=exam,
                    question=question,
                    text_answer='Essay',
                    score=70.0,
                )
        return assignments

    def test_get_returns_latest_module_scores_and_answer_fallback(self):
        grammar_exam, _question = self.exams['GRAMMAR']
        StudentExamAssignment.objects.create(
            student=self.student,
            exam=grammar_exam,
            assigned_by=self.instructor,
            status='TAMAMLANDI',
            achieved_score=40.0,
        )
        assignments = self._create_completed_assignments()
        self.client.force_authenticate(self.instructor)

        response = self.client.get(
            f'/api/exams/instructor/student-evaluation/{self.student.id}/'
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['evaluated_level'], 'B1')
        self.assertEqual(response.data['scores']['grammar_score'], 82.5)
        self.assertEqual(response.data['scores']['writing_score'], 70.0)
        self.assertIsNone(response.data['scores']['speaking_score'])
        self.assertEqual(response.data['sources']['grammar']['assignment_id'], assignments['GRAMMAR'].id)
        self.assertEqual(response.data['sources']['writing']['source'], 'student_answer_score')
        self.assertEqual(response.data['average_score'], 79.38)

    def test_get_resets_module_scores_after_latest_evaluation(self):
        self._create_completed_assignments()
        StudentLevelEvaluation.objects.create(
            student=self.student,
            instructor=self.instructor,
            evaluated_level='B1',
            grammar_score=82.5,
            reading_score=75.0,
            listening_score=90.0,
            writing_score=70.0,
            average_score=79.38,
            is_passed=False,
            assigned_new_level='B1',
        )
        self.client.force_authenticate(self.instructor)

        reset_response = self.client.get(
            f'/api/exams/instructor/student-evaluation/{self.student.id}/'
        )

        self.assertEqual(reset_response.status_code, 200)
        self.assertTrue(all(score is None for score in reset_response.data['scores'].values()))
        self.assertIsNone(reset_response.data['average_score'])
        self.assertEqual(reset_response.data['sources'], {})

        grammar_exam, _question = self.exams['GRAMMAR']
        new_assignment = StudentExamAssignment.objects.create(
            student=self.student,
            exam=grammar_exam,
            assigned_by=self.instructor,
            status='TAMAMLANDI',
            achieved_score=88.0,
        )

        new_period_response = self.client.get(
            f'/api/exams/instructor/student-evaluation/{self.student.id}/'
        )

        self.assertEqual(new_period_response.status_code, 200)
        self.assertEqual(new_period_response.data['scores']['grammar_score'], 88.0)
        self.assertEqual(
            new_period_response.data['sources']['grammar']['assignment_id'],
            new_assignment.id,
        )

    def test_get_forbids_non_instructor_and_wrong_branch(self):
        for user in (self.student, self.german_instructor):
            self.client.force_authenticate(user)
            response = self.client.get(
                f'/api/exams/instructor/student-evaluation/{self.student.id}/'
            )
            self.assertEqual(response.status_code, 403)

    def test_post_creates_history_computes_average_and_updates_profile(self):
        self.client.force_authenticate(self.instructor)

        response = self.client.post(
            f'/api/exams/instructor/student-evaluation/{self.student.id}/',
            {
                'grammar_score': 80,
                'reading_score': 70,
                'listening_score': 60,
                'writing_score': 90,
                'speaking_score': 100,
                'average_score': 1,
                'is_passed': True,
                'assigned_new_level': 'B2',
                'instructor_notes': 'Ready for B2',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        evaluation = StudentLevelEvaluation.objects.get(student=self.student)
        self.assertEqual(evaluation.evaluated_level, 'B1')
        self.assertEqual(evaluation.average_score, 80.0)
        self.assertEqual(evaluation.assigned_new_level, 'B2')
        self.student.student_profile.refresh_from_db()
        self.assertEqual(self.student.student_profile.level, 'B2')

    def test_post_validation_errors_do_not_create_evaluation(self):
        self.client.force_authenticate(self.instructor)
        endpoint = f'/api/exams/instructor/student-evaluation/{self.student.id}/'
        valid_payload = {
            'grammar_score': 80,
            'reading_score': 70,
            'listening_score': 60,
            'writing_score': 90,
            'is_passed': True,
            'assigned_new_level': 'B2',
        }

        invalid_payloads = [
            {**valid_payload, 'grammar_score': None},
            {**valid_payload, 'reading_score': 101},
            {**valid_payload, 'is_passed': 'true'},
            {**valid_payload, 'assigned_new_level': 'D1'},
        ]
        for payload in invalid_payloads:
            response = self.client.post(endpoint, payload, format='json')
            self.assertEqual(response.status_code, 400)

        self.assertFalse(StudentLevelEvaluation.objects.exists())
        self.student.student_profile.refresh_from_db()
        self.assertEqual(self.student.student_profile.level, 'B1')

    def test_profile_save_failure_rolls_back_evaluation(self):
        self.client.force_authenticate(self.instructor)
        payload = {
            'grammar_score': 80,
            'reading_score': 70,
            'listening_score': 60,
            'writing_score': 90,
            'is_passed': True,
            'assigned_new_level': 'B2',
        }

        with patch('accounts.models.StudentProfile.save', side_effect=RuntimeError('save failed')):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    f'/api/exams/instructor/student-evaluation/{self.student.id}/',
                    payload,
                    format='json',
                )

        self.assertFalse(StudentLevelEvaluation.objects.exists())
