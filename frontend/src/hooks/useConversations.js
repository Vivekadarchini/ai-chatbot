import { useCallback, useEffect, useState } from 'react';

const STORAGE_KEY = 'eduassist_conversations_v1';

function createEmptyConversation() {
  return {
    id: `conv_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    title: 'New conversation',
    createdAt: new Date().toISOString(),
    messages: [],
  };
}

function loadInitialConversations() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [createEmptyConversation()];
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    return [createEmptyConversation()];
  } catch {
    return [createEmptyConversation()];
  }
}

export function useConversations() {
  const [conversations, setConversations] = useState(loadInitialConversations);
  const [activeId, setActiveId] = useState(() => loadInitialConversations()[0].id);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
    } catch {
      // Ignore storage quota issues
    }
  }, [conversations]);

  const activeConversation =
    conversations.find((c) => c.id === activeId) || conversations[0];

  const startNewConversation = useCallback(() => {
    const existingEmpty = conversations.find((c) => c.messages.length === 0);
    if (existingEmpty) {
      setActiveId(existingEmpty.id);
      return;
    }
    const fresh = createEmptyConversation();
    setConversations((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
  }, [conversations]);

  const appendMessage = useCallback((conversationId, message) => {
    setConversations((prev) =>
      prev.map((conv) => {
        if (conv.id !== conversationId) return conv;
        const nextMessages = [...conv.messages, message];
        const nextTitle =
          conv.messages.length === 0 && message.role === 'user'
            ? message.content.slice(0, 42) + (message.content.length > 42 ? '…' : '')
            : conv.title;
        return { ...conv, title: nextTitle, messages: nextMessages };
      })
    );
  }, []);

  const clearActiveConversation = useCallback(() => {
    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === activeConversation?.id
          ? { ...conv, title: 'New conversation', messages: [] }
          : conv
      )
    );
  }, [activeConversation?.id]);

  const deleteConversation = useCallback(
    (id) => {
      setConversations((prev) => {
        const filtered = prev.filter((c) => c.id !== id);
        if (filtered.length === 0) {
          const fresh = createEmptyConversation();
          setActiveId(fresh.id);
          return [fresh];
        }
        if (activeId === id) {
          setActiveId(filtered[0].id);
        }
        return filtered;
      });
    },
    [activeId]
  );

  return {
    conversations,
    activeConversation,
    activeId: activeConversation?.id,
    setActiveId,
    startNewConversation,
    appendMessage,
    clearActiveConversation,
    deleteConversation,
  };
}
