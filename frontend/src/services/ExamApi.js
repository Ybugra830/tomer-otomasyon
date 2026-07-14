import { api } from './api';

export const startExam = async () => {
  try {
    const response = await api.post('exams/start/');
    return response.data;
  } catch (error) {
    console.error('Error starting exam:', error);
    throw error;
  }
};

export const submitAnswer = async (sessionId, questionId, selectedOption) => {
  try {
    const response = await api.post('exams/submit-answer/', {
      session_id: sessionId,
      question_id: questionId,
      selected_option: selectedOption,
    });
    return response.data;
  } catch (error) {
    console.error('Error submitting answer:', error);
    throw error;
  }
};

export const getExamResult = async (sessionId) => {
  try {
    const response = await api.get(`exams/result/${sessionId}/`);
    return response.data;
  } catch (error) {
    console.error('Error getting exam result:', error);
    throw error;
  }
};

export default {
  startExam,
  submitAnswer,
  getExamResult,
};
