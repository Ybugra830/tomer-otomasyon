import { api } from './api';

export const getStudentDetails = async (id) => {
    const response = await api.get(`basvuru-detay/${id}/`);
    return response.data;
};

export const reviewStudentApplication = async (id, action) => {
    const response = await api.post(`basvuru-incele/${id}/`, { action });
    return response.data;
};
