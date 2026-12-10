from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from unittest.mock import patch

from accounts.models import CustomUser
from api.models import Seviye
from .models import (
    LevelExam,
    Question,
    StudentAnswer,
    StudentExamAssignment,
    StudentExamResult,
    StudentExamSession,
    StudentLevelEvaluation,
)
from .level_rules import get_student_level_status


class ExamSecurityAndCompletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level = Seviye.objects.create(ad='A1')
        cls.english_exam = LevelExam.objects.create(
            title='English Exam', language='ingilizce', level=cls.level, is_published=True,
        )
        cls.german_exam = LevelExam.objects.create(
            title='German Exam', language='almanca', level=cls.level, is_published=True,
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
            is_published=True,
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


class InstructorExamAssignmentRuleTests(TestCase):
    language_displays = {
        'ingilizce': 'İngilizce',
        'almanca': 'Almanca',
        'turkce': 'Türkçe',
    }

    def setUp(self):
        self.client = APIClient()
        self.sequence = 0

    def _create_context(self, language='ingilizce', estimated_level='A1'):
        self.sequence += 1
        suffix = f'{language}-{estimated_level}-{self.sequence}'
        estimated, _ = Seviye.objects.get_or_create(ad=estimated_level)
        other_level_name = 'B1' if estimated_level != 'B1' else 'A1'
        other_level, _ = Seviye.objects.get_or_create(ad=other_level_name)

        instructor = CustomUser.objects.create_user(
            username=f'instructor-{suffix}',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        instructor.instructor_profile.department = language
        instructor.instructor_profile.save(update_fields=['department'])

        student = CustomUser.objects.create_user(
            username=f'student-{suffix}',
            password='test-pass',
            user_type='STUDENT',
        )
        student.student_profile.language = self.language_displays[language]
        student.student_profile.level = estimated_level
        student.student_profile.save(update_fields=['language', 'level'])

        placement = LevelExam.objects.create(
            title=f'{suffix} placement',
            exam_type='PLACEMENT',
            language=language,
            level=estimated,
            is_published=True,
        )
        module = LevelExam.objects.create(
            title=f'{suffix} grammar',
            exam_type='GRAMMAR',
            language=language,
            level=estimated,
            is_published=True,
        )
        wrong_placement = LevelExam.objects.create(
            title=f'{suffix} wrong placement',
            exam_type='PLACEMENT',
            language=language,
            level=other_level,
            is_published=True,
        )
        wrong_module = LevelExam.objects.create(
            title=f'{suffix} wrong grammar',
            exam_type='GRAMMAR',
            language=language,
            level=other_level,
            is_published=True,
        )
        return {
            'instructor': instructor,
            'student': student,
            'level': estimated,
            'placement': placement,
            'module': module,
            'wrong_placement': wrong_placement,
            'wrong_module': wrong_module,
        }

    def _assign(self, context, *exams):
        self.client.force_authenticate(context['instructor'])
        return self.client.post(
            '/api/exams/instructor/assign-exams/',
            {
                'student_id': context['student'].id,
                'exam_ids': [exam.id for exam in exams],
            },
            format='json',
        )

    def test_unconfirmed_students_can_only_receive_matching_placement_in_all_languages(self):
        for language in self.language_displays:
            for estimated_level in ('A1', 'B2'):
                with self.subTest(language=language, estimated_level=estimated_level):
                    context = self._create_context(
                        language=language,
                        estimated_level=estimated_level,
                    )

                    success_response = self._assign(context, context['placement'])
                    module_response = self._assign(context, context['module'])
                    wrong_level_response = self._assign(context, context['wrong_placement'])

                    self.assertEqual(success_response.status_code, 201)
                    self.assertEqual(module_response.status_code, 400)
                    self.assertEqual(wrong_level_response.status_code, 400)
                    self.assertEqual(
                        StudentExamAssignment.objects.filter(student=context['student']).count(),
                        1,
                    )

    def test_mixed_unconfirmed_request_is_rejected_without_partial_assignment(self):
        context = self._create_context(estimated_level='B1')

        response = self._assign(context, context['placement'], context['module'])

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            StudentExamAssignment.objects.filter(student=context['student']).exists()
        )

    def test_confirmed_student_can_only_receive_matching_modules(self):
        for language in self.language_displays:
            with self.subTest(language=language):
                context = self._create_context(language=language, estimated_level='B1')
                StudentExamResult.objects.create(
                    user=context['student'],
                    exam=context['placement'],
                    score=80,
                    is_passed=True,
                )

                placement_response = self._assign(context, context['placement'])
                module_response = self._assign(context, context['module'])
                wrong_level_response = self._assign(context, context['wrong_module'])

                self.assertEqual(placement_response.status_code, 400)
                self.assertEqual(module_response.status_code, 201)
                self.assertEqual(wrong_level_response.status_code, 400)
                self.assertEqual(
                    StudentExamAssignment.objects.filter(student=context['student']).count(),
                    1,
                )

    def test_dashboard_summary_exposes_confirmed_level_without_overwriting_estimate(self):
        context = self._create_context(estimated_level='A1')
        self.client.force_authenticate(context['instructor'])

        unconfirmed_response = self.client.get('/api/instructor-dashboard-summary/')
        unconfirmed_student = next(
            item for item in unconfirmed_response.data['student_list']
            if item['id'] == context['student'].id
        )
        self.assertEqual(unconfirmed_student['level'], 'A1')
        self.assertIsNone(unconfirmed_student['kesinlesmis_seviye'])

        StudentExamResult.objects.create(
            user=context['student'],
            exam=context['placement'],
            score=75,
            is_passed=True,
        )
        confirmed_response = self.client.get('/api/instructor-dashboard-summary/')
        confirmed_student = next(
            item for item in confirmed_response.data['student_list']
            if item['id'] == context['student'].id
        )
        self.assertEqual(confirmed_student['level'], 'A1')
        self.assertEqual(confirmed_student['kesinlesmis_seviye'], 'A1')

    def test_completed_adaptive_session_and_evaluation_are_confirmation_evidence(self):
        context = self._create_context(estimated_level='A1')
        profile = context['student'].student_profile
        self.assertIsNone(get_student_level_status(profile)['confirmed_level'])

        session = StudentExamSession.objects.create(
            student=context['student'],
            exam=context['placement'],
            current_level=context['level'],
            is_completed=True,
        )
        self.assertEqual(get_student_level_status(profile)['confirmed_level'], 'A1')

        session.delete()
        StudentLevelEvaluation.objects.create(
            student=context['student'],
            instructor=context['instructor'],
            evaluated_level='A1',
            average_score=70,
            is_passed=True,
            assigned_new_level='A1',
        )
        self.assertEqual(get_student_level_status(profile)['confirmed_level'], 'A1')


class StudentOwnEvaluationListApiTests(TestCase):
    endpoint = '/api/exams/student/evaluations/'

    @classmethod
    def setUpTestData(cls):
        cls.level = Seviye.objects.create(ad='B1')
        cls.student = CustomUser.objects.create_user(
            username='results-student',
            password='test-pass',
            user_type='STUDENT',
        )
        cls.other_student = CustomUser.objects.create_user(
            username='other-results-student',
            password='test-pass',
            user_type='STUDENT',
        )
        cls.instructor = CustomUser.objects.create_user(
            username='results-instructor',
            password='test-pass',
            user_type='INSTRUCTOR',
        )
        cls.admin = CustomUser.objects.create_user(
            username='results-admin',
            password='test-pass',
            user_type='ADMIN',
        )

        cls.standard_exam = LevelExam.objects.create(
            title='B1 Okuma Modülü',
            exam_type='READING',
            language='ingilizce',
            level=cls.level,
            passing_score=70,
        )
        cls.strict_exam = LevelExam.objects.create(
            title='B1 Yazma Modülü',
            exam_type='WRITING',
            language='ingilizce',
            level=cls.level,
            passing_score=80,
        )

        cls.success_evaluation = StudentLevelEvaluation.objects.create(
            student=cls.student,
            instructor=cls.instructor,
            evaluated_level='B1',
            average_score=82.345,
            is_passed=True,
            assigned_new_level='B2',
        )
        cls.retry_evaluation = StudentLevelEvaluation.objects.create(
            student=cls.student,
            instructor=cls.instructor,
            evaluated_level='B1',
            average_score=49.5,
            is_passed=False,
            assigned_new_level='B1',
        )
        StudentLevelEvaluation.objects.create(
            student=cls.other_student,
            instructor=cls.instructor,
            evaluated_level='B1',
            average_score=100,
            is_passed=True,
            assigned_new_level='B2',
        )

        cls.success_assignment = StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.standard_exam,
            assigned_by=cls.instructor,
            status='TAMAMLANDI',
            achieved_score=75,
        )
        cls.retry_assignment = StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.strict_exam,
            assigned_by=cls.instructor,
            status='TAMAMLANDI',
            achieved_score=79,
        )
        cls.failed_assignment = StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.standard_exam,
            assigned_by=cls.instructor,
            status='BASARISIZ',
            achieved_score=95,
        )
        cls.pending_assignment = StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.standard_exam,
            assigned_by=cls.instructor,
            status='BEKLIYOR',
            achieved_score=99,
        )
        cls.ungraded_assignment = StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.strict_exam,
            assigned_by=cls.instructor,
            status='TAMAMLANDI',
            achieved_score=None,
        )
        StudentExamAssignment.objects.create(
            student=cls.other_student,
            exam=cls.standard_exam,
            assigned_by=cls.instructor,
            status='TAMAMLANDI',
            achieved_score=100,
        )

        base_time = timezone.now()
        StudentLevelEvaluation.objects.filter(pk=cls.success_evaluation.pk).update(
            created_at=base_time - timedelta(days=4)
        )
        StudentExamAssignment.objects.filter(pk=cls.success_assignment.pk).update(
            assigned_at=base_time - timedelta(days=3)
        )
        StudentExamAssignment.objects.filter(pk=cls.retry_assignment.pk).update(
            assigned_at=base_time - timedelta(days=2)
        )
        StudentExamAssignment.objects.filter(pk=cls.failed_assignment.pk).update(
            assigned_at=base_time - timedelta(days=1)
        )
        StudentLevelEvaluation.objects.filter(pk=cls.retry_evaluation.pk).update(
            created_at=base_time
        )

    def setUp(self):
        self.client = APIClient()

    def test_combines_own_results_with_statuses_and_newest_first(self):
        self.client.force_authenticate(self.student)

        response = self.client.get(self.endpoint)

        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(
            [item['id'] for item in response.data],
            [
                f'evaluation-{self.retry_evaluation.id}',
                f'assignment-{self.failed_assignment.id}',
                f'assignment-{self.retry_assignment.id}',
                f'assignment-{self.success_assignment.id}',
                f'evaluation-{self.success_evaluation.id}',
            ],
        )
        self.assertEqual(
            [item['status'] for item in response.data],
            [
                'RETRY_REQUIRED',
                'RETRY_REQUIRED',
                'RETRY_REQUIRED',
                'SUCCESS',
                'SUCCESS',
            ],
        )
        self.assertEqual(response.data[-1]['score'], 82.34)
        self.assertEqual(len({item['id'] for item in response.data}), len(response.data))

    def test_omits_pending_ungraded_and_other_student_records(self):
        self.client.force_authenticate(self.student)

        response = self.client.get(self.endpoint)
        returned_ids = {item['id'] for item in response.data}

        self.assertNotIn(f'assignment-{self.pending_assignment.id}', returned_ids)
        self.assertNotIn(f'assignment-{self.ungraded_assignment.id}', returned_ids)
        self.assertEqual(len(response.data), 5)

    def test_requires_student_authentication(self):
        anonymous_response = self.client.get(self.endpoint)
        self.assertEqual(anonymous_response.status_code, 401)

        for user in (self.instructor, self.admin):
            with self.subTest(user_type=user.user_type):
                self.client.force_authenticate(user)
                response = self.client.get(self.endpoint)
                self.assertEqual(response.status_code, 403)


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


class Phase1ExamRBACAndIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level_a1 = Seviye.objects.create(ad='A1')
        cls.level_b1 = Seviye.objects.create(ad='B1')

        cls.admin = CustomUser.objects.create_user(
            username='p1-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.en_instructor = CustomUser.objects.create_user(
            username='p1-en-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
        )
        cls.en_instructor.instructor_profile.department = 'ingilizce'
        cls.en_instructor.instructor_profile.save(update_fields=['department'])

        cls.de_instructor = CustomUser.objects.create_user(
            username='p1-de-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
        )
        cls.de_instructor.instructor_profile.department = 'almanca'
        cls.de_instructor.instructor_profile.save(update_fields=['department'])

        cls.en_student = CustomUser.objects.create_user(
            username='77700011122',
            password='student-password',
            user_type='STUDENT',
        )
        cls.en_student.student_profile.language = 'İngilizce'
        cls.en_student.student_profile.level = 'B1'
        cls.en_student.student_profile.identity_no = '77700011122'
        cls.en_student.student_profile.save(update_fields=['language', 'level', 'identity_no'])

        cls.de_student = CustomUser.objects.create_user(
            username='77700011133',
            password='student-password',
            user_type='STUDENT',
        )
        cls.de_student.student_profile.language = 'Almanca'
        cls.de_student.student_profile.level = 'A1'
        cls.de_student.student_profile.identity_no = '77700011133'
        cls.de_student.student_profile.save(update_fields=['language', 'level', 'identity_no'])

        cls.published_en_exam = LevelExam.objects.create(
            title='Published English Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=cls.level_b1,
            is_published=True,
        )
        cls.unpublished_en_exam = LevelExam.objects.create(
            title='Draft English Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=cls.level_b1,
            is_published=False,
        )
        cls.published_de_exam = LevelExam.objects.create(
            title='Published German Placement',
            exam_type='PLACEMENT',
            language='almanca',
            level=cls.level_a1,
            is_published=True,
        )

        cls.en_writing_question = Question.objects.create(
            level=cls.level_b1,
            language='ingilizce',
            question_type='WRITING',
            text='Write a short paragraph.',
        )
        cls.published_en_exam.questions.add(cls.en_writing_question)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()

    def test_get_static_exam_questions_blocks_fallback_unpublished_unassigned_and_wrong_branch(self):
        # Anonymous -> 401
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/').status_code,
            401,
        )

        # Non-existent exam -> 404 (no LevelExam.objects.first() fallback)
        self.client.force_authenticate(self.en_student)
        self.assertEqual(
            self.client.get('/api/exams/student/get-exam-questions/999999/').status_code,
            404,
        )

        # Student without assignment on published exam -> 403
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/').status_code,
            403,
        )

        # Student with assignment on UNPUBLISHED exam -> 403
        StudentExamAssignment.objects.create(
            student=self.en_student,
            exam=self.unpublished_en_exam,
            assigned_by=self.en_instructor,
            status='BEKLIYOR',
        )
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.unpublished_en_exam.id}/').status_code,
            403,
        )

        # Student with COMPLETED assignment on published exam -> 403
        completed = StudentExamAssignment.objects.create(
            student=self.en_student,
            exam=self.published_en_exam,
            assigned_by=self.en_instructor,
            status='TAMAMLANDI',
        )
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/').status_code,
            403,
        )
        completed.delete()

        # Student with ACTIVE assignment on published exam -> 200
        StudentExamAssignment.objects.create(
            student=self.en_student,
            exam=self.published_en_exam,
            assigned_by=self.en_instructor,
            status='BEKLIYOR',
        )
        ok_student = self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/')
        self.assertEqual(ok_student.status_code, 200)
        self.assertEqual(ok_student.data['exam']['id'], self.published_en_exam.id)

        # Instructor wrong branch -> 403, own branch -> 200
        self.client.force_authenticate(self.de_instructor)
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/').status_code,
            403,
        )
        self.client.force_authenticate(self.en_instructor)
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.published_en_exam.id}/').status_code,
            200,
        )

        # Admin -> 200
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.get(f'/api/exams/student/get-exam-questions/{self.unpublished_en_exam.id}/').status_code,
            200,
        )

    def test_admin_assign_exam_enforces_role_and_instructor_branch(self):
        endpoint = '/api/exams/admin/assign/'

        # Anonymous -> 401
        self.assertEqual(
            self.client.post(endpoint, {'tc_pasaport_no': self.en_student.username}, format='json').status_code,
            401,
        )

        # Student -> 403
        self.client.force_authenticate(self.en_student)
        self.assertEqual(
            self.client.post(endpoint, {'tc_pasaport_no': self.en_student.username}, format='json').status_code,
            403,
        )

        # Instructor assigning another branch's student -> 403
        self.client.force_authenticate(self.de_instructor)
        self.assertEqual(
            self.client.post(
                endpoint,
                {'tc_pasaport_no': self.en_student.username, 'exam_id': self.published_de_exam.id},
                format='json',
            ).status_code,
            403,
        )

        # Instructor assigning another branch's exam to own student -> 403
        self.client.force_authenticate(self.en_instructor)
        self.assertEqual(
            self.client.post(
                endpoint,
                {'tc_pasaport_no': self.en_student.username, 'exam_id': self.published_de_exam.id},
                format='json',
            ).status_code,
            403,
        )

        # Instructor assigning own-branch exam to own-branch student -> 201
        ok_inst = self.client.post(
            endpoint,
            {'tc_pasaport_no': self.en_student.username, 'exam_id': self.published_en_exam.id},
            format='json',
        )
        self.assertEqual(ok_inst.status_code, 201)

        # Admin assigning German exam to German student -> 201
        self.client.force_authenticate(self.admin)
        ok_admin = self.client.post(
            endpoint,
            {'tc_pasaport_no': self.de_student.username, 'exam_id': self.published_de_exam.id},
            format='json',
        )
        self.assertEqual(ok_admin.status_code, 201)

    def test_instructor_submit_grade_enforces_role_and_branch(self):
        endpoint = '/api/exams/instructor/submit-grade/'
        answer = StudentAnswer.objects.create(
            student=self.en_student,
            exam=self.published_en_exam,
            question=self.en_writing_question,
            text_answer='Sample essay answer',
        )

        # Anonymous -> 401
        self.assertEqual(
            self.client.post(endpoint, {'answer_id': answer.id, 'is_writing_successful': True}, format='json').status_code,
            401,
        )

        # Student & Admin -> 403
        for user in (self.en_student, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(
                self.client.post(endpoint, {'answer_id': answer.id, 'is_writing_successful': True}, format='json').status_code,
                403,
            )

        # Different branch instructor -> 403
        self.client.force_authenticate(self.de_instructor)
        self.assertEqual(
            self.client.post(endpoint, {'answer_id': answer.id, 'is_writing_successful': True}, format='json').status_code,
            403,
        )

        # Matching branch instructor -> 200
        self.client.force_authenticate(self.en_instructor)
        ok_response = self.client.post(
            endpoint,
            {'answer_id': answer.id, 'is_writing_successful': True},
            format='json',
        )
        self.assertEqual(ok_response.status_code, 200)

    def test_instructor_level_up_requires_role_branch_and_evaluation_with_writing_score(self):
        endpoint = '/api/exams/instructor/level-up/'

        # Anonymous -> 401
        self.assertEqual(
            self.client.post(endpoint, {'student_id': self.en_student.id, 'new_level': 'B2'}, format='json').status_code,
            401,
        )

        # Student & Admin -> 403
        for user in (self.en_student, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(
                self.client.post(endpoint, {'student_id': self.en_student.id, 'new_level': 'B2'}, format='json').status_code,
                403,
            )

        # Wrong branch instructor -> 403
        self.client.force_authenticate(self.de_instructor)
        self.assertEqual(
            self.client.post(endpoint, {'student_id': self.en_student.id, 'new_level': 'B2'}, format='json').status_code,
            403,
        )

        # Matching branch instructor WITHOUT evaluation -> 400
        self.client.force_authenticate(self.en_instructor)
        self.assertEqual(
            self.client.post(endpoint, {'student_id': self.en_student.id, 'new_level': 'B2'}, format='json').status_code,
            400,
        )

        # Evaluation WITHOUT writing_score -> 400
        StudentLevelEvaluation.objects.create(
            student=self.en_student,
            instructor=self.en_instructor,
            evaluated_level='B1',
            grammar_score=80,
            writing_score=None,
            average_score=80,
            is_passed=True,
            assigned_new_level='B2',
        )
        self.assertEqual(
            self.client.post(endpoint, {'student_id': self.en_student.id, 'new_level': 'B2'}, format='json').status_code,
            400,
        )

        # Evaluation WITH writing_score -> 200
        StudentLevelEvaluation.objects.create(
            student=self.en_student,
            instructor=self.en_instructor,
            evaluated_level='B1',
            grammar_score=80,
            writing_score=85,
            average_score=82.5,
            is_passed=True,
            assigned_new_level='B2',
        )
        ok_response = self.client.post(
            endpoint,
            {'student_id': self.en_student.id, 'new_level': 'B2'},
            format='json',
        )
        self.assertEqual(ok_response.status_code, 200)
        self.en_student.student_profile.refresh_from_db()
        self.assertEqual(self.en_student.student_profile.level, 'B2')

    def test_student_pending_exams_requires_student_role(self):
        endpoint = '/api/exams/my-assignments/'
        self.assertEqual(self.client.get(endpoint).status_code, 401)

        for non_student in (self.admin, self.en_instructor):
            self.client.force_authenticate(non_student)
            self.assertEqual(self.client.get(endpoint).status_code, 403)

        self.client.force_authenticate(self.en_student)
        self.assertEqual(self.client.get(endpoint).status_code, 200)


class Phase3ExamsPerformanceConsistencyAndLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level_a1 = Seviye.objects.create(ad='A1')
        cls.level_b1 = Seviye.objects.create(ad='B1')

        cls.admin = CustomUser.objects.create_user(
            username='p3-admin',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.en_instructor = CustomUser.objects.create_user(
            username='p3-en-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
            first_name='Can',
            last_name='Hoca',
        )
        cls.en_instructor.instructor_profile.department = 'ingilizce'
        cls.en_instructor.instructor_profile.save(update_fields=['department'])

        cls.de_instructor = CustomUser.objects.create_user(
            username='p3-de-instructor',
            password='instructor-password',
            user_type='INSTRUCTOR',
        )
        cls.de_instructor.instructor_profile.department = 'almanca'
        cls.de_instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='88800011122',
            password='student-password',
            user_type='STUDENT',
            first_name='Ece',
            last_name='Demir',
        )
        cls.student.student_profile.language = 'İngilizce'
        cls.student.student_profile.level = 'B1'
        cls.student.student_profile.identity_no = '88800011122'
        cls.student.student_profile.save(update_fields=['language', 'level', 'identity_no'])

        cls.exams = []
        cls.questions = []
        for idx in range(5):
            exam = LevelExam.objects.create(
                title=f'P3 English Exam {idx}',
                exam_type='PLACEMENT' if idx == 0 else 'GRAMMAR',
                language='ingilizce',
                level=cls.level_b1,
                is_published=True,
            )
            mc_q = Question.objects.create(
                level=cls.level_b1,
                language='ingilizce',
                question_type='GRAMMAR',
                text=f'P3 MC Question {idx}',
                option_a='A',
                option_b='B',
                option_c='C',
                option_d='D',
                correct_answer='A',
            )
            writing_q = Question.objects.create(
                level=cls.level_b1,
                language='ingilizce',
                question_type='WRITING',
                text=f'P3 Writing Question {idx}',
            )
            exam.questions.add(mc_q, writing_q)
            cls.exams.append(exam)
            cls.questions.append((mc_q, writing_q))

            StudentAnswer.objects.create(
                student=cls.student,
                exam=exam,
                question=writing_q,
                text_answer=f'Essay response {idx}',
            )

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()

    def test_admin_exam_list_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.en_instructor)
        # 1: user.refresh_from_db, 2: instructor_profile, 3: LevelExam select_related('level')
        with self.assertNumQueries(3):
            response = self.client.get('/api/exams/admin/list/')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data), 5)

    def test_admin_question_pool_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.en_instructor)
        with self.assertNumQueries(3):
            response = self.client.get('/api/exams/admin/questions/')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data), 10)

    def test_instructor_pending_writings_has_no_n_plus_one_queries(self):
        self.client.force_authenticate(self.en_instructor)
        # 1: StudentAnswer select_related('student', 'exam', 'question') (instructor_profile cached)
        with self.assertNumQueries(1):
            response = self.client.get('/api/exams/instructor/pending-writings/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 5)

    def test_duplicate_static_exam_submission_is_rejected_with_400(self):
        exam = self.exams[0]
        mc_q, _writing_q = self.questions[0]
        StudentExamAssignment.objects.create(
            student=self.student,
            exam=exam,
            assigned_by=self.en_instructor,
            status='BEKLIYOR',
        )
        self.client.force_authenticate(self.student)

        first = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {'answers': [{'question_id': mc_q.id, 'selected_option': 'A'}]},
            format='json',
        )
        second = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {'answers': [{'question_id': mc_q.id, 'selected_option': 'A'}]},
            format='json',
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 400)

    def test_student_cannot_access_admin_exam_or_question_detail_or_toggle(self):
        exam = self.exams[0]
        mc_q, _writing_q = self.questions[0]
        self.client.force_authenticate(self.student)

        self.assertEqual(self.client.get(f'/api/exams/admin/questions/{mc_q.id}/').status_code, 403)
        self.assertEqual(self.client.get(f'/api/exams/admin/detail/{exam.id}/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/exams/admin/toggle-status/{exam.id}/').status_code, 403)

    def test_g2_g4_g5_g6_flows_record_experiment_event_logs(self):
        from analytics.models import ExperimentEventLog

        exam = self.exams[0]
        mc_q, writing_q = self.questions[0]

        # G4: Instructor assigns placement exam
        self.client.force_authenticate(self.en_instructor)
        assign_resp = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [exam.id]},
            format='json',
        )
        self.assertEqual(assign_resp.status_code, 201)
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G4',
                action_type='EXAM_ASSIGN',
                actor=self.en_instructor,
                is_success=True,
            ).exists()
        )

        # G2: Student submits static exam
        self.client.force_authenticate(self.student)
        submit_resp = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {
                'answers': [
                    {'question_id': mc_q.id, 'selected_option': 'A'},
                    {'question_id': writing_q.id, 'text_answer': 'My essay'},
                ],
            },
            format='json',
        )
        self.assertEqual(submit_resp.status_code, 200)
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G2',
                action_type='EXAM_SUBMIT',
                actor=self.student,
                is_success=True,
            ).exists()
        )

        # G5: Instructor grades writing answer
        writing_answer = StudentAnswer.objects.get(
            student=self.student,
            exam=exam,
            question=writing_q,
        )
        self.client.force_authenticate(self.en_instructor)
        grade_resp = self.client.post(
            '/api/exams/instructor/submit-grade/',
            {'answer_id': writing_answer.id, 'is_writing_successful': True},
            format='json',
        )
        self.assertEqual(grade_resp.status_code, 200)
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G5',
                action_type='WRITING_GRADE',
                actor=self.en_instructor,
                is_success=True,
            ).exists()
        )

        # G6: Instructor saves level evaluation and levels up student
        eval_resp = self.client.post(
            f'/api/exams/instructor/student-evaluation/{self.student.id}/',
            {
                'grammar_score': 85,
                'reading_score': 80,
                'listening_score': 90,
                'writing_score': 88,
                'is_passed': True,
                'assigned_new_level': 'B2',
            },
            format='json',
        )
        self.assertEqual(eval_resp.status_code, 201)
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G6',
                action_type='LEVEL_EVALUATION_SAVE',
                actor=self.en_instructor,
                is_success=True,
            ).exists()
        )

        level_up_resp = self.client.post(
            '/api/exams/instructor/level-up/',
            {'student_id': self.student.id, 'new_level': 'C1'},
            format='json',
        )
        self.assertEqual(level_up_resp.status_code, 200)
        self.assertTrue(
            ExperimentEventLog.objects.filter(
                task_code='G6',
                action_type='LEVEL_UP',
                actor=self.en_instructor,
                is_success=True,
            ).exists()
        )
        self.student.student_profile.refresh_from_db()
        self.assertEqual(self.student.student_profile.level, 'C1')


class AdaptiveExamBugRegressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level_a1 = Seviye.objects.create(ad='A1')
        cls.student = CustomUser.objects.create_user(
            username='adaptive-reg-student',
            password='StudentPassword123!',
            user_type='STUDENT',
            is_active=True,
        )
        cls.student.student_profile.language = 'İngilizce'
        cls.student.student_profile.level = 'A1'
        cls.student.student_profile.approval_status = 'ONAYLANDI'
        cls.student.student_profile.is_approved = True
        cls.student.student_profile.save()

        # Optionless WRITING question that MUST be skipped by adaptive exam (BUG-04)
        cls.writing_q = Question.objects.create(
            text='Write an essay without options',
            question_type='WRITING',
            level=cls.level_a1,
            language='ingilizce',
            option_a='',
            option_b='',
            option_c='',
            option_d='',
            correct_answer='',
        )
        # Valid 4-option MC question
        cls.mc_q = Question.objects.create(
            text='What is 2 + 2?',
            question_type='GRAMMAR',
            level=cls.level_a1,
            language='ingilizce',
            option_a='4',
            option_b='3',
            option_c='5',
            option_d='6',
            correct_answer='A',
        )
        cls.placement_exam = LevelExam.objects.create(
            title='Published Adaptive Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=cls.level_a1,
            is_published=True,
        )
        StudentExamAssignment.objects.create(
            student=cls.student,
            exam=cls.placement_exam,
            status='BEKLIYOR',
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.student)

    def test_bug01_and_bug04_adaptive_start_skips_writing_reuses_session_and_submits_on_postgres(self):
        # Legacy adaptive endpoints are permanently disabled (410 Gone) even with an active PLACEMENT assignment
        start_resp = self.client.post('/api/exams/start/', {}, format='json')
        self.assertEqual(start_resp.status_code, 410)
        self.assertEqual(StudentExamSession.objects.filter(student=self.student).count(), 0)

        submit_resp = self.client.post(
            '/api/exams/submit-answer/',
            {
                'session_id': 1,
                'question_id': self.mc_q.id,
                'selected_option': 'A',
            },
            format='json',
        )
        self.assertEqual(submit_resp.status_code, 410)
        self.student.student_profile.refresh_from_db()
        self.assertIsNone(self.student.student_profile.confirmed_level)

        result_resp = self.client.get('/api/exams/result/1/')
        self.assertEqual(result_resp.status_code, 410)


class FullCycleAndPublishFilterRegressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level_a1 = Seviye.objects.create(ad='A1')
        cls.level_a2 = Seviye.objects.create(ad='A2')
        cls.level_c2 = Seviye.objects.create(ad='C2')

        cls.instructor = CustomUser.objects.create_user(
            username='tr-inst-reg',
            password='Password123!',
            user_type='INSTRUCTOR',
        )
        cls.instructor.instructor_profile.department = 'turkce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='tr-student-reg',
            password='Password123!',
            user_type='STUDENT',
        )
        cls.student.student_profile.language = 'Türkçe'
        cls.student.student_profile.level = 'A2'
        cls.student.student_profile.save(update_fields=['language', 'level'])

        cls.draft_placement = LevelExam.objects.create(
            title='Draft TR Placement',
            exam_type='PLACEMENT',
            language='turkce',
            level=cls.level_a2,
            is_published=False,
        )
        cls.wrong_lang_exam = LevelExam.objects.create(
            title='Published EN Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=cls.level_a2,
            is_published=True,
        )
        cls.published_placement = LevelExam.objects.create(
            title='Published TR Placement',
            exam_type='PLACEMENT',
            language='turkce',
            level=cls.level_a2,
            passing_score=60,
            is_published=True,
        )
        cls.placement_q = Question.objects.create(
            level=cls.level_a2,
            language='turkce',
            question_type='GRAMMAR',
            text='Placement Q1',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        cls.published_placement.questions.add(cls.placement_q)

        cls.a1_writing_exam = LevelExam.objects.create(
            title='Türkçe A1 Yazma Sınavı',
            exam_type='WRITING',
            language='turkce',
            level=cls.level_a1,
            passing_score=60,
            is_published=True,
        )
        cls.a1_writing_q = Question.objects.create(
            level=cls.level_a1,
            language='turkce',
            question_type='WRITING',
            text='A1 kompozisyon yazınız.',
        )
        cls.a1_writing_exam.questions.add(cls.a1_writing_q)

    def setUp(self):
        self.client = APIClient()

    def test_available_exams_hides_draft_and_wrong_language_exams(self):
        StudentExamAssignment.objects.create(
            student=self.student, exam=self.draft_placement, status='BEKLIYOR'
        )
        StudentExamAssignment.objects.create(
            student=self.student, exam=self.wrong_lang_exam, status='BEKLIYOR'
        )
        StudentExamAssignment.objects.create(
            student=self.student, exam=self.published_placement, status='BEKLIYOR'
        )
        self.client.force_authenticate(self.student)

        resp = self.client.get('/api/exams/student/available-exams/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([item['exam']['id'] for item in resp.data], [self.published_placement.id])

    def test_static_placement_confirms_level_and_writing_numeric_score_persists_to_results(self):
        StudentExamAssignment.objects.create(
            student=self.student, exam=self.published_placement, status='BEKLIYOR'
        )
        self.client.force_authenticate(self.student)

        # Fail A2 placement -> confirmed A1
        submit_resp = self.client.post(
            f'/api/exams/submit-static-exam/{self.published_placement.id}/',
            {'answers': [{'question_id': self.placement_q.id, 'selected_option': 'D'}]},
            format='json',
        )
        self.assertEqual(submit_resp.status_code, 200)
        self.student.student_profile.refresh_from_db()
        status_info = get_student_level_status(self.student.student_profile)
        self.assertEqual(status_info['confirmed_level'], 'A1')

        # Instructor assigns A1 writing exam, student submits, instructor grades 85
        self.client.force_authenticate(self.instructor)
        assign_resp = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [self.a1_writing_exam.id]},
            format='json',
        )
        self.assertEqual(assign_resp.status_code, 201)

        self.client.force_authenticate(self.student)
        w_submit = self.client.post(
            f'/api/exams/submit-static-exam/{self.a1_writing_exam.id}/',
            {'answers': [{'question_id': self.a1_writing_q.id, 'selected_option': 'Benim adım Hassan.'}]},
            format='json',
        )
        self.assertEqual(w_submit.status_code, 200)

        w_answer = StudentAnswer.objects.get(student=self.student, exam=self.a1_writing_exam)
        self.client.force_authenticate(self.instructor)
        grade_resp = self.client.post(
            '/api/exams/instructor/submit-grade/',
            {'answer_id': w_answer.id, 'is_writing_successful': True, 'score': 85},
            format='json',
        )
        self.assertEqual(grade_resp.status_code, 200)
        self.assertEqual(grade_resp.data['score'], 85.0)

        # Student results endpoint includes writing score 85
        self.client.force_authenticate(self.student)
        results_resp = self.client.get('/api/exams/student/evaluations/')
        self.assertEqual(results_resp.status_code, 200)
        self.assertTrue(
            any(r['exam_name'] == 'Türkçe A1 Yazma Sınavı' and r['score'] == 85.0 for r in results_resp.data)
        )

    def test_level_up_rejects_above_c2(self):
        self.client.force_authenticate(self.instructor)
        resp = self.client.post(
            '/api/exams/instructor/level-up/',
            {'student_id': self.student.id, 'new_level': 'C3'},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)


class QuestionAudioCleanupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level = Seviye.objects.create(ad='B1')
        cls.admin = CustomUser.objects.create_user(
            username='audio-cleanup-admin',
            password='test-pass',
            user_type='ADMIN',
            is_staff=True,
        )

    def setUp(self):
        import tempfile
        from django.test import override_settings

        self._temp_dir = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._temp_dir.name)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(self._temp_dir.cleanup)
        self.client = APIClient()

    def test_deleting_question_removes_audio_file_on_commit(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        audio = SimpleUploadedFile('sample.mp3', b'ID3-fake-mp3-content', content_type='audio/mpeg')
        question = Question.objects.create(
            level=self.level,
            language='turkce',
            question_type='LISTENING',
            text='Dinleme sorusu',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
            audio_file=audio,
        )
        file_name = question.audio_file.name
        storage = question.audio_file.storage
        self.assertTrue(storage.exists(file_name))

        self.client.force_authenticate(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(f'/api/exams/admin/questions/{question.id}/')

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Question.objects.filter(id=question.id).exists())
        self.assertFalse(storage.exists(file_name))

    def test_updating_question_audio_removes_old_file_and_keeps_new_file(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        old_audio = SimpleUploadedFile('old.mp3', b'old-audio-bytes', content_type='audio/mpeg')
        question = Question.objects.create(
            level=self.level,
            language='turkce',
            question_type='LISTENING',
            text='Güncellenecek dinleme sorusu',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
            audio_file=old_audio,
        )
        old_name = question.audio_file.name
        storage = question.audio_file.storage
        self.assertTrue(storage.exists(old_name))

        new_audio = SimpleUploadedFile('new.mp3', b'new-audio-bytes', content_type='audio/mpeg')
        with self.captureOnCommitCallbacks(execute=True):
            question.audio_file = new_audio
            question.save()

        new_name = question.audio_file.name
        self.assertNotEqual(old_name, new_name)
        self.assertFalse(storage.exists(old_name))
        self.assertTrue(storage.exists(new_name))

    def test_rolled_back_delete_preserves_audio_file(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.db import transaction

        audio = SimpleUploadedFile('keep.mp3', b'keep-audio-bytes', content_type='audio/mpeg')
        question = Question.objects.create(
            level=self.level,
            language='turkce',
            question_type='LISTENING',
            text='Rollback testi sorusu',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
            audio_file=audio,
        )
        file_name = question.audio_file.name
        storage = question.audio_file.storage

        try:
            with self.captureOnCommitCallbacks(execute=True):
                with transaction.atomic():
                    question.delete()
                    raise RuntimeError('Simulated failure')
        except RuntimeError:
            pass

        self.assertTrue(storage.exists(file_name))


class CrossStudentIDORAndOwnershipSecurityTests(TestCase):
    def setUp(self):
        from accounts.models import StudentProfile

        self.client = APIClient()
        self.level_a1 = Seviye.objects.create(ad='A1')
        self.student_a = CustomUser.objects.create_user(
            username='idor-student-a',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        self.student_b = CustomUser.objects.create_user(
            username='idor-student-b',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        StudentProfile.objects.filter(user=self.student_a).update(
            language='turkce', level='A1', is_approved=True, approval_status='ONAYLANDI'
        )
        StudentProfile.objects.filter(user=self.student_b).update(
            language='turkce', level='A1', is_approved=True, approval_status='ONAYLANDI'
        )
        self.exam = LevelExam.objects.create(
            title='IDOR Test Sınavı',
            exam_type='PLACEMENT',
            language='turkce',
            level=self.level_a1,
            is_published=True,
            total_questions=1,
        )
        self.question = Question.objects.create(
            level=self.level_a1,
            language='turkce',
            question_type='GRAMMAR',
            text='IDOR Soru 1',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        self.exam.questions.add(self.question)

    def test_student_cannot_submit_other_student_assignment_or_read_other_student_session_result(self):
        assignment_b = StudentExamAssignment.objects.create(
            student=self.student_b,
            exam=self.exam,
            status='BEKLIYOR',
        )
        session_b = StudentExamSession.objects.create(
            student=self.student_b,
            exam=self.exam,
            current_level=self.level_a1,
            is_completed=True,
        )

        self.client.force_authenticate(self.student_a)

        # 1. Öğrenci A, Öğrenci B'nin assignment_id'si ile sınav gönderemez
        submit_resp = self.client.post(
            f'/api/exams/submit-static-exam/{self.exam.id}/{assignment_b.id}/',
            {'answers': [{'question_id': self.question.id, 'selected_option': 'A'}]},
            format='json',
        )
        self.assertIn(submit_resp.status_code, (403, 404))
        assignment_b.refresh_from_db()
        self.assertEqual(assignment_b.status, 'BEKLIYOR')

        # 2. Öğrenci A, Öğrenci B'nin uyarlanabilir sınav sonucunu okuyamaz (kapsam dışı -> 410 Gone)
        result_resp = self.client.get(f'/api/exams/result/{session_b.id}/')
        self.assertIn(result_resp.status_code, (403, 404, 410))


class AdminExamFilterAndDeleteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.level_a1 = Seviye.objects.create(ad='A1')
        self.admin = CustomUser.objects.create_user(
            username='exam-admin-filter',
            password='admin-password',
            user_type='ADMIN',
            is_staff=True,
        )
        self.instructor_tr = CustomUser.objects.create_user(
            username='exam-inst-tr-filter',
            password='inst-password',
            user_type='INSTRUCTOR',
        )
        self.instructor_tr.instructor_profile.department = 'turkce'
        self.instructor_tr.instructor_profile.save(update_fields=['department'])

        self.student = CustomUser.objects.create_user(
            username='exam-student-filter',
            password='student-password',
            user_type='STUDENT',
        )

        self.q_tr = Question.objects.create(
            level=self.level_a1,
            language='turkce',
            question_type='GRAMMAR',
            text='Türkçe özel arama sorusu',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        self.q_en = Question.objects.create(
            level=self.level_a1,
            language='ingilizce',
            question_type='LISTENING',
            text='English listening target item',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='B',
        )

        self.exam_tr = LevelExam.objects.create(
            title='Türkçe A1 Gramer',
            exam_type='GRAMMAR',
            language='turkce',
            level=self.level_a1,
            total_questions=1,
            is_published=True,
        )
        self.exam_tr.questions.add(self.q_tr)

        self.exam_en = LevelExam.objects.create(
            title='English A1 Listening',
            exam_type='LISTENING',
            language='ingilizce',
            level=self.level_a1,
            total_questions=1,
            is_published=False,
        )
        self.exam_en.questions.add(self.q_en)

    def test_admin_can_filter_exams_and_questions_by_language_and_search(self):
        self.client.force_authenticate(self.admin)

        en_exams = self.client.get('/api/exams/admin/list/?language=ingilizce&search=Listening')
        self.assertEqual(en_exams.status_code, 200)
        self.assertEqual([item['id'] for item in en_exams.data], [self.exam_en.id])

        en_questions = self.client.get(
            '/api/exams/admin/questions/?language=ingilizce&question_type=LISTENING&search=target'
        )
        self.assertEqual(en_questions.status_code, 200)
        self.assertEqual([item['id'] for item in en_questions.data], [self.q_en.id])

    def test_instructor_cannot_override_language_filter_on_admin_list(self):
        self.client.force_authenticate(self.instructor_tr)
        resp = self.client.get('/api/exams/admin/list/?language=ingilizce')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([item['id'] for item in resp.data], [self.exam_tr.id])

    def test_admin_can_delete_unused_exam_without_removing_pool_questions(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.delete(f'/api/exams/admin/detail/{self.exam_en.id}/')
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(LevelExam.objects.filter(id=self.exam_en.id).exists())
        self.assertTrue(Question.objects.filter(id=self.q_en.id).exists())

    def test_exam_delete_blocks_student_cross_branch_and_assigned_exams(self):
        self.client.force_authenticate(self.student)
        self.assertEqual(
            self.client.delete(f'/api/exams/admin/detail/{self.exam_en.id}/').status_code,
            403,
        )

        self.client.force_authenticate(self.instructor_tr)
        self.assertEqual(
            self.client.delete(f'/api/exams/admin/detail/{self.exam_en.id}/').status_code,
            403,
        )

        StudentExamAssignment.objects.create(
            student=self.student,
            exam=self.exam_tr,
            status='BEKLIYOR',
        )
        self.client.force_authenticate(self.admin)
        assigned_resp = self.client.delete(f'/api/exams/admin/detail/{self.exam_tr.id}/')
        self.assertEqual(assigned_resp.status_code, 400)
        self.assertTrue(LevelExam.objects.filter(id=self.exam_tr.id).exists())


class P0ExamIntegrityAndScoringRegressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.level_a1 = Seviye.objects.create(ad='A1')
        cls.level_b1 = Seviye.objects.create(ad='B1')
        cls.level_b2 = Seviye.objects.create(ad='B2')

        cls.admin = CustomUser.objects.create_user(
            username='p0-exam-admin',
            password='Password123!',
            user_type='ADMIN',
            is_staff=True,
        )
        cls.instructor = CustomUser.objects.create_user(
            username='p0-exam-instructor',
            password='Password123!',
            user_type='INSTRUCTOR',
        )
        cls.instructor.instructor_profile.department = 'ingilizce'
        cls.instructor.instructor_profile.save(update_fields=['department'])

        cls.student = CustomUser.objects.create_user(
            username='p0-exam-student',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        cls.student.student_profile.language = 'İngilizce'
        cls.student.student_profile.level = 'B1'
        cls.student.student_profile.estimated_level = 'B1'
        cls.student.student_profile.identity_no = 'p0-exam-student'
        cls.student.student_profile.approval_status = 'ONAYLANDI'
        cls.student.student_profile.is_approved = True
        cls.student.student_profile.save()

    def setUp(self):
        self.client = APIClient()

    def test_unanswered_mc_questions_count_against_total_and_empty_submit_scores_zero(self):
        exam = LevelExam.objects.create(
            title='4 Question Grammar',
            exam_type='GRAMMAR',
            language='ingilizce',
            level=self.level_b1,
            passing_score=70,
            is_published=True,
        )
        questions = [
            Question.objects.create(
                level=self.level_b1,
                language='ingilizce',
                question_type='GRAMMAR',
                text=f'Q{i}',
                option_a='A',
                option_b='B',
                option_c='C',
                option_d='D',
                correct_answer='A',
            )
            for i in range(4)
        ]
        exam.questions.add(*questions)
        StudentExamAssignment.objects.create(student=self.student, exam=exam, status='BEKLIYOR')

        self.client.force_authenticate(self.student)
        partial_resp = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {'answers': [{'question_id': questions[0].id, 'selected_option': 'A'}]},
            format='json',
        )
        self.assertEqual(partial_resp.status_code, 200)
        self.assertEqual(partial_resp.data['score'], 25.0)
        self.assertEqual(partial_resp.data['total_mc_questions'], 4)

        StudentExamAssignment.objects.create(student=self.student, exam=exam, status='BEKLIYOR')
        empty_resp = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {'answers': []},
            format='json',
        )
        self.assertEqual(empty_resp.status_code, 200)
        self.assertEqual(empty_resp.data['score'], 0.0)

    def test_unpublished_exam_cannot_be_assigned_or_submitted_and_inactive_student_blocked(self):
        draft_exam = LevelExam.objects.create(
            title='Draft Exam',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level_b1,
            is_published=False,
        )
        q = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='Draft Q',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        draft_exam.questions.add(q)

        self.client.force_authenticate(self.instructor)
        assign_draft = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [draft_exam.id]},
            format='json',
        )
        self.assertEqual(assign_draft.status_code, 400)

        admin_assign_draft = self.client.post(
            '/api/exams/admin/assign/',
            {'tc_pasaport_no': self.student.username, 'exam_id': draft_exam.id},
            format='json',
        )
        self.assertEqual(admin_assign_draft.status_code, 400)

        # Direct DB assignment on draft exam still blocked on submit
        StudentExamAssignment.objects.create(student=self.student, exam=draft_exam, status='BEKLIYOR')
        self.client.force_authenticate(self.student)
        submit_draft = self.client.post(
            f'/api/exams/submit-static-exam/{draft_exam.id}/',
            {'answers': [{'question_id': q.id, 'selected_option': 'A'}]},
            format='json',
        )
        self.assertEqual(submit_draft.status_code, 403)

        # Inactive / rejected student cannot be assigned published exam
        pub_exam = LevelExam.objects.create(
            title='Pub Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level_b1,
            is_published=True,
        )
        pub_exam.questions.add(q)
        rejected_student = CustomUser.objects.create_user(
            username='p0-rejected-student',
            password='Password123!',
            user_type='STUDENT',
            is_active=False,
        )
        rejected_student.student_profile.language = 'İngilizce'
        rejected_student.student_profile.level = 'B1'
        rejected_student.student_profile.identity_no = 'p0-rejected-student'
        rejected_student.student_profile.approval_status = 'REDDEDILDI'
        rejected_student.student_profile.save()

        self.client.force_authenticate(self.instructor)
        assign_rejected = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': rejected_student.id, 'exam_ids': [pub_exam.id]},
            format='json',
        )
        self.assertEqual(assign_rejected.status_code, 400)

    def test_general_placement_without_level_can_be_assigned_to_unconfirmed_student(self):
        general_placement = LevelExam.objects.create(
            title='General Placement',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=None,
            is_published=True,
        )
        q = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='General Q',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        general_placement.questions.add(q)

        self.client.force_authenticate(self.instructor)
        resp = self.client.post(
            '/api/exams/instructor/assign-exams/',
            {'student_id': self.student.id, 'exam_ids': [general_placement.id]},
            format='json',
        )
        self.assertEqual(resp.status_code, 201)

    def test_multi_writing_grading_waits_for_all_uses_passing_score_and_preserves_estimate(self):
        exam = LevelExam.objects.create(
            title='Mixed Placement 70',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level_b1,
            passing_score=70,
            is_published=True,
        )
        mc_q = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='MC1',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        w1 = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='WRITING',
            text='Essay 1',
        )
        w2 = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='WRITING',
            text='Essay 2',
        )
        exam.questions.add(mc_q, w1, w2)
        StudentExamAssignment.objects.create(student=self.student, exam=exam, status='BEKLIYOR')

        self.client.force_authenticate(self.student)
        self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/',
            {
                'answers': [
                    {'question_id': mc_q.id, 'selected_option': 'A'},
                    {'question_id': w1.id, 'text_answer': 'First essay'},
                    {'question_id': w2.id, 'text_answer': 'Second essay'},
                ],
            },
            format='json',
        )

        ans_w1 = StudentAnswer.objects.get(student=self.student, exam=exam, question=w1)
        ans_w2 = StudentAnswer.objects.get(student=self.student, exam=exam, question=w2)

        self.client.force_authenticate(self.instructor)
        first_grade = self.client.post(
            '/api/exams/instructor/submit-grade/',
            {'answer_id': ans_w1.id, 'score': 40, 'feedback': 'Geliştirilmeli'},
            format='json',
        )
        self.assertEqual(first_grade.status_code, 200)
        self.assertEqual(first_grade.data['status'], 'partial')
        self.assertEqual(first_grade.data['pending_writing_count'], 1)
        self.assertFalse(StudentExamResult.objects.filter(user=self.student, exam=exam).exists())

        # Second writing score 40 -> overall (1 + 0.4 + 0.4) / 3 * 100 = 60.0 < passing_score(70) -> FAIL (downgrade B1 -> A2)
        second_grade = self.client.post(
            '/api/exams/instructor/submit-grade/',
            {'answer_id': ans_w2.id, 'score': 40, 'feedback': 'Yetersiz'},
            format='json',
        )
        self.assertEqual(second_grade.status_code, 200)
        self.assertEqual(second_grade.data['status'], 'success')
        self.assertEqual(second_grade.data['success_rate'], 60.0)
        self.assertFalse(second_grade.data['is_passed'])
        self.assertEqual(second_grade.data['assigned_level'], 'A2')

        ans_w1.refresh_from_db()
        self.assertEqual(ans_w1.instructor_feedback, 'Geliştirilmeli')

        # Estimated level preserved as B1 while confirmed level became A2
        self.student.student_profile.refresh_from_db()
        self.assertEqual(self.student.student_profile.estimated_level, 'B1')
        self.assertEqual(self.student.student_profile.confirmed_level, 'A2')

        self.client.force_authenticate(self.student)
        me_resp = self.client.get('/api/accounts/me/')
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.data['tahminiSeviye'], 'B1')
        self.assertEqual(me_resp.data['kesinSeviye'], 'A2')

    def test_question_update_persists_and_detail_returns_correct_answer(self):
        q = Question.objects.create(
            level=self.level_a1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='Original question',
            option_a='A',
            option_b='B',
            option_c='C',
            option_d='D',
            correct_answer='A',
        )
        self.client.force_authenticate(self.instructor)
        put_resp = self.client.put(
            f'/api/exams/admin/questions/{q.id}/',
            {
                'text': 'Updated question',
                'option_a': 'One',
                'option_b': 'Two',
                'option_c': 'Three',
                'option_d': 'Four',
                'correct_answer': 'C',
            },
            format='json',
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(put_resp.data['text'], 'Updated question')
        self.assertEqual(put_resp.data['correct_answer'], 'C')

        get_resp = self.client.get(f'/api/exams/admin/questions/{q.id}/')
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.data['correct_answer'], 'C')

    def test_adaptive_exam_requires_assignment_and_result_get_never_downgrades(self):
        self.client.force_authenticate(self.student)
        # Legacy adaptive endpoints are disabled (410 Gone) and never mutate level or create sessions
        start_resp = self.client.post('/api/exams/start/', {}, format='json')
        self.assertEqual(start_resp.status_code, 410)
        self.assertEqual(LevelExam.objects.count(), 0)

        exam = LevelExam.objects.create(
            title='Adaptive Historical',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level_a1,
            is_published=True,
        )
        session = StudentExamSession.objects.create(
            student=self.student,
            exam=exam,
            current_level=self.level_a1,
            question_counter=1,
            correct_counter=1,
            is_completed=True,
        )
        self.student.student_profile.level = 'B2'
        self.student.student_profile.confirmed_level = 'B2'
        self.student.student_profile.save(update_fields=['level', 'confirmed_level'])

        result_resp = self.client.get(f'/api/exams/result/{session.id}/')
        self.assertEqual(result_resp.status_code, 410)
        self.student.student_profile.refresh_from_db()
        self.assertEqual(self.student.student_profile.level, 'B2')
        self.assertEqual(self.student.student_profile.confirmed_level, 'B2')

    def test_protected_listening_audio_stream_and_media_blocked(self):
        import shutil
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        temp_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(temp_dir, ignore_errors=True))

        other_student = CustomUser.objects.create_user(
            username='p0-audio-other-stu',
            password='Password123!',
            user_type='STUDENT',
            is_active=True,
        )
        de_instructor = CustomUser.objects.create_user(
            username='p0-audio-de-inst',
            password='Password123!',
            user_type='INSTRUCTOR',
            is_active=True,
        )
        de_instructor.instructor_profile.department = 'almanca'
        de_instructor.instructor_profile.sicil_no = 'P0-DE-AUD'
        de_instructor.instructor_profile.save(update_fields=['department', 'sicil_no'])

        with override_settings(MEDIA_ROOT=temp_dir, DEBUG=True):
            q = Question.objects.create(
                level=self.level_b1,
                language='ingilizce',
                question_type='LISTENING',
                text='Listen carefully',
                option_a='A',
                option_b='B',
                option_c='C',
                option_d='D',
                correct_answer='A',
                audio_file=SimpleUploadedFile('listening.mp3', b'ID3-AUDIO-DATA', content_type='audio/mpeg'),
            )
            exam = LevelExam.objects.create(
                title='Listening Exam',
                exam_type='LISTENING',
                language='ingilizce',
                level=self.level_b1,
                is_published=True,
            )
            exam.questions.add(q)
            StudentExamAssignment.objects.create(
                student=self.student,
                exam=exam,
                assigned_by=self.instructor,
                status='BEKLIYOR',
            )

            audio_api_url = f'/api/exams/questions/{q.id}/audio/'
            self.assertEqual(self.client.get(q.audio_file.url).status_code, 404)
            self.assertEqual(self.client.get(audio_api_url).status_code, 401)

            self.client.force_authenticate(other_student)
            self.assertEqual(self.client.get(audio_api_url).status_code, 403)

            self.client.force_authenticate(de_instructor)
            self.assertEqual(self.client.get(audio_api_url).status_code, 403)

            for authorized in (self.student, self.instructor, self.admin):
                self.client.force_authenticate(authorized)
                resp = self.client.get(audio_api_url)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(b''.join(resp.streaming_content), b'ID3-AUDIO-DATA')

            self.client.force_authenticate(self.student)
            q_resp = self.client.get(f'/api/exams/student/get-exam-questions/{exam.id}/')
            self.assertEqual(q_resp.status_code, 200)
            self.assertIn(audio_api_url, q_resp.data['questions'][0]['audio_file'])
            self.assertNotIn('/media/', q_resp.data['questions'][0]['audio_file'])

    def test_evaluation_summary_passing_threshold_and_dashboard_estimated_level_separation(self):
        exam = LevelExam.objects.create(
            title='Baraj 70 Reading',
            exam_type='READING',
            language='ingilizce',
            level=self.level_b1,
            passing_score=70,
            is_published=True,
        )
        StudentExamAssignment.objects.create(
            student=self.student,
            exam=exam,
            assigned_by=self.instructor,
            status='TAMAMLANDI',
            achieved_score=60.0,
        )

        self.client.force_authenticate(self.instructor)
        eval_resp = self.client.get(f'/api/exams/instructor/student-evaluation/{self.student.id}/')
        self.assertEqual(eval_resp.status_code, 200)
        self.assertEqual(eval_resp.data['sources']['reading']['passing_score'], 70.0)
        self.assertFalse(eval_resp.data['sources']['reading']['is_passed'])

        # Place student from estimated B1 to confirmed C1
        from accounts.services import student_level_update
        student_level_update(student=self.student, new_level='C1', confirm=True)

        dash_resp = self.client.get('/api/instructor-dashboard-summary/')
        self.assertEqual(dash_resp.status_code, 200)
        row = next(item for item in dash_resp.data['student_list'] if item['id'] == self.student.id)
        self.assertEqual(row['tahmini_seviye'], 'B1')
        self.assertEqual(row['estimated_level'], 'B1')
        self.assertEqual(row['kesinlesmis_seviye'], 'C1')

    def test_p1_4_5_and_item_9_exam_questions_assignment_id_and_completed_review_security(self):
        other_student = CustomUser.objects.create_user(
            username='review-other-stu',
            password='StrongPassword123!',
            user_type='STUDENT',
            is_active=True,
        )
        other_student.student_profile.language = 'ingilizce'
        other_student.student_profile.level = 'B1'
        other_student.student_profile.approval_status = 'ONAYLANDI'
        other_student.student_profile.is_approved = True
        other_student.student_profile.save()

        q1 = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='Choose the correct verb form.',
            option_a='goes',
            option_b='go',
            option_c='going',
            option_d='gone',
            correct_answer='A',
        )
        q2 = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='Choose the correct article.',
            option_a='a',
            option_b='an',
            option_c='the',
            option_d='-',
            correct_answer='B',
        )
        q_write = Question.objects.create(
            level=self.level_b1,
            language='ingilizce',
            question_type='WRITING',
            text='Write a short paragraph about your city.',
            correct_answer=None,
        )

        exam = LevelExam.objects.create(
            title='B1 Detaylı Analiz Sınavı',
            exam_type='PLACEMENT',
            language='ingilizce',
            level=self.level_b1,
            duration=30,
            passing_score=70,
            is_published=True,
        )
        exam.questions.add(q1, q2, q_write)

        assignment = StudentExamAssignment.objects.create(
            student=self.student,
            exam=exam,
            assigned_by=self.instructor,
            status='BEKLIYOR',
        )

        # 1. Aktif sınavda get-exam-questions assignment_id döner, correct_answer sızdırmaz
        self.client.force_authenticate(self.student)
        q_resp = self.client.get(f'/api/exams/student/get-exam-questions/{exam.id}/')
        self.assertEqual(q_resp.status_code, 200)
        self.assertEqual(q_resp.data['assignment_id'], assignment.id)
        for q_item in q_resp.data['questions']:
            self.assertNotIn('correct_answer', q_item)

        # 2. BEKLIYOR durumundaki sınavda detaylı analiz 403 döner ve doğru cevap sızmaz
        pending_review = self.client.get(f'/api/exams/student/assignment-review/{assignment.id}/')
        self.assertEqual(pending_review.status_code, 403)
        self.assertNotIn('questions', pending_review.data)

        # 3. Sınavı çöz ve gönder -> TAMAMLANDI
        submit_resp = self.client.post(
            f'/api/exams/submit-static-exam/{exam.id}/{assignment.id}/',
            {
                'answers': [
                    {'question_id': q1.id, 'selected_option': 'A'},
                    {'question_id': q2.id, 'selected_option': 'C'},
                    {'question_id': q_write.id, 'text_answer': 'My city is peaceful and historic.'},
                ]
            },
            format='json',
        )
        self.assertEqual(submit_resp.status_code, 200)

        # Eğitmen yazma sorusunu puanlasın
        writing_ans = StudentAnswer.objects.get(student=self.student, exam=exam, question=q_write)
        self.client.force_authenticate(self.instructor)
        grade_resp = self.client.post(
            '/api/exams/instructor/submit-grade/',
            {
                'answer_id': writing_ans.id,
                'score': 88,
                'is_writing_successful': True,
                'feedback': 'Güzel akıcılık.',
            },
            format='json',
        )
        self.assertEqual(grade_resp.status_code, 200)

        # 4. IDOR: Başka öğrenci bu tamamlanmış sınavın analizine erişemez (403)
        self.client.force_authenticate(other_student)
        idor_resp = self.client.get(f'/api/exams/student/assignment-review/{assignment.id}/')
        self.assertEqual(idor_resp.status_code, 403)

        # 5. Sahibi öğrenci TAMAMLANDI sınavın analizini görebilir
        self.client.force_authenticate(self.student)
        eval_list = self.client.get('/api/exams/student/evaluations/')
        self.assertEqual(eval_list.status_code, 200)
        matching = [r for r in eval_list.data if r.get('assignment_id') == assignment.id]
        self.assertEqual(len(matching), 1)
        self.assertTrue(matching[0]['can_review'])

        review_resp = self.client.get(f'/api/exams/student/assignment-review/{assignment.id}/')
        self.assertEqual(review_resp.status_code, 200)
        self.assertEqual(review_resp.data['summary']['correct_count'], 1)
        self.assertEqual(review_resp.data['summary']['wrong_count'], 1)
        self.assertEqual(review_resp.data['summary']['writing_count'], 1)

        by_qid = {item['question_id']: item for item in review_resp.data['questions']}
        self.assertEqual(by_qid[q1.id]['student_answer'], 'A')
        self.assertEqual(by_qid[q1.id]['correct_answer'], 'A')
        self.assertTrue(by_qid[q1.id]['is_correct'])
        self.assertEqual(by_qid[q1.id]['status'], 'CORRECT')

        self.assertEqual(by_qid[q2.id]['student_answer'], 'C')
        self.assertEqual(by_qid[q2.id]['correct_answer'], 'B')
        self.assertFalse(by_qid[q2.id]['is_correct'])
        self.assertEqual(by_qid[q2.id]['status'], 'WRONG')

        self.assertEqual(by_qid[q_write.id]['student_text'], 'My city is peaceful and historic.')
        self.assertEqual(by_qid[q_write.id]['instructor_score'], 88.0)
        self.assertEqual(by_qid[q_write.id]['instructor_feedback'], 'Güzel akıcılık.')

        # 6. Olmayan atama ID'si -> 404
        missing_resp = self.client.get('/api/exams/student/assignment-review/999999/')
        self.assertEqual(missing_resp.status_code, 404)


class P2ExamAndQuestionCrudTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.level_a1 = Seviye.objects.create(ad='A1')
        self.admin = CustomUser.objects.create_user(
            username='p2-crud-admin',
            password='AdminPassword123!',
            user_type='ADMIN',
            is_staff=True,
        )
        self.instructor_en = CustomUser.objects.create_user(
            username='p2-crud-inst-en',
            password='InstPassword123!',
            user_type='INSTRUCTOR',
        )
        self.instructor_en.instructor_profile.department = 'ingilizce'
        self.instructor_en.instructor_profile.save()

        self.instructor_de = CustomUser.objects.create_user(
            username='p2-crud-inst-de',
            password='InstPassword123!',
            user_type='INSTRUCTOR',
        )
        self.instructor_de.instructor_profile.department = 'almanca'
        self.instructor_de.instructor_profile.save()

        self.exam_en = LevelExam.objects.create(
            title='Original English Exam',
            exam_type='GRAMMAR',
            language='ingilizce',
            level=self.level_a1,
            duration=45,
            passing_score=70,
            is_published=False,
        )
        self.q_en = Question.objects.create(
            level=self.level_a1,
            language='ingilizce',
            question_type='GRAMMAR',
            text='Initial MC question',
            option_a='A1',
            option_b='B1',
            option_c='C1',
            option_d='D1',
            correct_answer='A',
        )

    def test_p2_exam_patch_updates_metadata_validates_bounds_and_enforces_branch(self):
        url = f'/api/exams/admin/detail/{self.exam_en.id}/'

        # Farklı branştaki eğitmen güncelleyemez (403)
        self.client.force_authenticate(self.instructor_de)
        self.assertEqual(
            self.client.patch(url, {'title': 'Hacked'}, format='json').status_code,
            403,
        )

        # Kendi branşındaki eğitmen geçersiz süre / baraj gönderirse 400
        self.client.force_authenticate(self.instructor_en)
        self.assertEqual(
            self.client.patch(url, {'duration': 0}, format='json').status_code,
            400,
        )
        self.assertEqual(
            self.client.patch(url, {'passing_score': 105}, format='json').status_code,
            400,
        )
        self.assertEqual(
            self.client.patch(url, {'title': '   '}, format='json').status_code,
            400,
        )

        # Geçerli PATCH günceller ve persist eder
        ok_resp = self.client.patch(
            url,
            {'title': 'Updated English Grammar', 'duration': 90, 'passing_score': 75},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.exam_en.refresh_from_db()
        self.assertEqual(self.exam_en.title, 'Updated English Grammar')
        self.assertEqual(self.exam_en.duration, 90)
        self.assertEqual(self.exam_en.passing_score, 75)

    def test_p2_question_patch_clears_options_when_switched_to_writing_and_blocks_cross_branch(self):
        url = f'/api/exams/admin/questions/{self.q_en.id}/'

        # Farklı branş -> 403
        self.client.force_authenticate(self.instructor_de)
        self.assertEqual(
            self.client.patch(url, {'text': 'Cross branch edit'}, format='json').status_code,
            403,
        )

        # WRITING tipine çevrilince çoktan seçmeli şıklar ve correct_answer temizlenir
        self.client.force_authenticate(self.admin)
        resp = self.client.patch(
            url,
            {'question_type': 'WRITING', 'text': 'Write a short essay.'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200)
        self.q_en.refresh_from_db()
        self.assertEqual(self.q_en.question_type, 'WRITING')
        self.assertIsNone(self.q_en.option_a)
        self.assertIsNone(self.q_en.correct_answer)


