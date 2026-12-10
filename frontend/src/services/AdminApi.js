import { api } from './api';

export const getAdminDashboardStats = async () => {
  const response = await api.get('admin/dashboard-stats/');
  return response.data;
};

export const getAdminStudents = async (params = {}) => {
  const response = await api.get('admin-dashboard-bekleyenler/', { params });
  return response.data;
};

export const getStudentDetails = async (id) => {
  const response = await api.get(`basvuru-detay/${id}/`);
  return response.data;
};

export const reviewStudentApplication = async (id, action) => {
  const response = await api.post(`basvuru-incele/${id}/`, { action });
  return response.data;
};

export const deleteStudent = async (studentId) => {
  const response = await api.delete(`accounts/student/${studentId}/`);
  return response.data;
};

export const getAdminInstructors = async (params = {}) => {
  const response = await api.get('accounts/instructor/list/', { params });
  return response.data;
};

export const createInstructor = async (payload) => {
  const response = await api.post('accounts/instructor/create/', payload);
  return response.data;
};

export const updateInstructor = async (id, payload) => {
  const response = await api.patch(`accounts/instructor/${id}/`, payload);
  return response.data;
};

export const deleteInstructor = async (id, { hard = false } = {}) => {
  const response = await api.delete(`accounts/instructor/${id}/`, {
    params: hard ? { hard: 'true' } : undefined,
  });
  return response.data;
};

export const resetInstructorPassword = async (id) => {
  const response = await api.post(`accounts/instructor/${id}/reset-password/`);
  return response.data;
};

export const getAdminAnnouncements = async (params = {}) => {
  const response = await api.get('communications/admin/announcements/', { params });
  return response.data;
};

export const createAdminAnnouncement = async (payload) => {
  const response = await api.post('communications/admin/announcements/', payload);
  return response.data;
};

export const deleteAdminAnnouncement = async (id) => {
  const response = await api.delete(`communications/admin/announcements/${id}/`);
  return response.data;
};
