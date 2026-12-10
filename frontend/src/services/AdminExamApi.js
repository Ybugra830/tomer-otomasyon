import { api } from './api';

// --- Admin Exam Endpoints ---

export const getAdminExams = async (params = {}) => {
  const response = await api.get('exams/admin/list/', { params });
  return response.data;
};

export const createAdminExam = async (examData) => {
  const response = await api.post('exams/admin/list/', examData);
  return response.data;
};

export const updateAdminExam = async (examId, payload) => {
  const response = await api.patch(`exams/admin/detail/${examId}/`, payload);
  return response.data;
};

export const deleteAdminExam = async (examId) => {
  const response = await api.delete(`exams/admin/detail/${examId}/`);
  return response.data;
};

export const getAdminQuestions = async (
  level = '',
  isReading = '',
  questionType = '',
  language = '',
  search = '',
) => {
  const params = new URLSearchParams();
  if (level) params.append('level', level);
  if (isReading) params.append('is_reading', isReading);
  if (questionType) params.append('question_type', questionType);
  if (language) params.append('language', language);
  if (search) params.append('search', search);

  const query = params.toString();
  const response = await api.get(`exams/admin/questions/${query ? `?${query}` : ''}`);
  return response.data;
};

export const createAdminQuestion = async (formData) => {
  // FormData boundary'sini merkezi api interceptor'ı Axios'a bırakır.
  const response = await api.post('exams/admin/questions/', formData);
  return response.data;
};

export const updateAdminQuestion = async (questionId, formData) => {
  const response = await api.patch(`exams/admin/questions/${questionId}/`, formData);
  return response.data;
};

export const deleteAdminQuestion = async (questionId) => {
  const response = await api.delete(`exams/admin/questions/${questionId}/`);
  return response.data;
};

export const getExamDetail = async (examId) => {
  const response = await api.get(`exams/admin/detail/${examId}/`);
  return response.data;
};

export const assignExam = async (tc_pasaport_no, exam_id = null) => {
  const payload = { tc_pasaport_no };
  if (exam_id) payload.exam_id = exam_id;
  const response = await api.post('exams/admin/assign/', payload);
  return response.data;
};

export const getMyPendingExams = async () => {
  const response = await api.get('exams/my-assignments/');
  return response.data;
};

export const toggleExamStatus = async (examId) => {
  const response = await api.post(`exams/admin/toggle-status/${examId}/`);
  return response.data;
};

export default {
  getAdminExams,
  createAdminExam,
  updateAdminExam,
  deleteAdminExam,
  getAdminQuestions,
  createAdminQuestion,
  updateAdminQuestion,
  deleteAdminQuestion,
  getExamDetail,
  assignExam,
  getMyPendingExams,
  toggleExamStatus,
};
