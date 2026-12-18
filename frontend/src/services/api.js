import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 300000,
});

export const api = {
  checkHealth: async () => {
    const res = await client.get('/api/health');
    return res.data;
  },

  classifyImage: async (file, onUploadProgress = null, threshold = 30.0) => {
    const formData = new FormData();
    formData.append('image', file);
    formData.append('confidence_threshold', threshold);

    const res = await client.post('/api/classify', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress,
    });
    return res.data;
  },

  classifyBulk: async (files, onUploadProgress = null, threshold = 30.0) => {
    const formData = new FormData();
    files.forEach((file, index) => {
      formData.append(`image_${index}`, file);
    });
    formData.append('confidence_threshold', threshold);

    const res = await client.post('/api/classify/bulk', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress,
    });
    return res.data;
  },

  downloadZip: (sessionId) => {
    const url = `${API_BASE_URL}/api/download/zip/${sessionId}`;
    window.open(url, '_blank');
  },

  downloadReport: (sessionId) => {
    const url = `${API_BASE_URL}/api/download/report/${sessionId}`;
    window.open(url, '_blank');
  },

  getHistory: async (limit = 50, offset = 0) => {
    const res = await client.get('/api/history', {
      params: { limit, offset },
    });
    return res.data;
  },

  deleteHistoryItem: async (id) => {
    const res = await client.delete(`/api/history/${id}`);
    return res.data;
  },

  clearAllHistory: async () => {
    const res = await client.delete('/api/history');
    return res.data;
  },

  getStats: async () => {
    const res = await client.get('/api/stats');
    return res.data;
  },
};

export default api;
