import axios from 'axios';

// Use same-origin relative URLs by default (works seamlessly with Vercel Services & Vite proxy).
// Strip any accidental trailing slash or trailing /api to prevent duplicate /api/api paths.
function normalizeBaseUrl(raw) {
  if (!raw) return '';
  return raw.trim().replace(/\/+$/, '').replace(/\/api$/, '');
}

const API_BASE = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL || '');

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
