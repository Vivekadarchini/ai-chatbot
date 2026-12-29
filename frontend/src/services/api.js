import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export async function checkHealth() {
  const { data } = await api.get('/health');
  return data;
}

export async function fetchDocuments() {
  const { data } = await api.get('/api/documents');
  return data;
}

export async function fetchDocumentById(documentId) {
  const { data } = await api.get(`/api/documents/${documentId}`);
  return data;
}

export async function sendChatQuestion(question) {
  const { data } = await api.post('/api/chat', { question });
  return data;
}
