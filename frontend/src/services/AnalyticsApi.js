import { api } from './api';

export const createExperimentEvent = async (payload) => {
  const response = await api.post('analytics/events/', payload);
  return response.data;
};

export const getAdminExperimentEvents = async (params = {}) => {
  const response = await api.get('analytics/admin/events/', { params });
  return response.data;
};
