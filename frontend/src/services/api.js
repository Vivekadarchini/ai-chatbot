import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export async function sendChatQuestion({
  question,
  history = [],
  preferredLanguage = 'auto',
  conversationId = null,
  signal,
}) {
  const { data } = await api.post(
    '/api/chat',
    {
      question,
      history,
      preferred_language: preferredLanguage,
      conversation_id: conversationId,
    },
    { signal }
  );
  return data;
}
