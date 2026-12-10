import { api } from '../services/api';

const resolveFilename = (url, fallbackFilename) => {
  if (fallbackFilename) return fallbackFilename;
  try {
    const cleanPath = String(url || '').split('?')[0];
    const lastSegment = cleanPath.split('/').filter(Boolean).pop();
    return lastSegment || 'dosya';
  } catch {
    return 'dosya';
  }
};

export const downloadAuthenticatedFile = async (url, fallbackFilename) => {
  if (!url) return;
  const response = await api.get(url, { responseType: 'blob' });
  const objectUrl = window.URL.createObjectURL(response.data);
  try {
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = resolveFilename(url, fallbackFilename);
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 1000);
  }
};

export const openAuthenticatedFile = async (url, fallbackFilename) => {
  if (!url) return;
  const response = await api.get(url, { responseType: 'blob' });
  const objectUrl = window.URL.createObjectURL(response.data);
  const openedWindow = window.open(objectUrl, '_blank', 'noopener,noreferrer');
  if (!openedWindow) {
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = resolveFilename(url, fallbackFilename);
    document.body.appendChild(link);
    link.click();
    link.remove();
  }
  window.setTimeout(() => window.URL.revokeObjectURL(objectUrl), 60000);
};
