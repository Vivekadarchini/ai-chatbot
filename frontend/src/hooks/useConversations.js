import { useCallback, useEffect, useState } from 'react';

const STORAGE_KEY = 'eduassist_conversations_v2';
const LEGACY_KEY = 'eduassist_conversations_v1';

export function createEmptyConversation() {
  return {
    id: `conv_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    title: 'New chat',
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    pinned: false,
    messages: [],
  };
}

export function generateTitleFromMessage(text) {
  const cleaned = text.replace(/\s+/g, ' ').trim();
  if (!cleaned) return 'New chat';
  // Drop trailing punctuation and keep concise parent-friendly title
  const stripped = cleaned.replace(/[?.!]+$/, '');
  const words = stripped.split(' ');
  const candidate = words.slice(0, 6).join(' ');
  if (candidate.length <= 40) {
    return words.length > 6 ? `${candidate}…` : candidate;
  }
  return `${candidate.slice(0, 39).trim()}…`;
}

function normalizeConversation(conv) {
  return {
    id: conv.id || `conv_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    title: conv.title || 'New chat',
    createdAt: conv.createdAt || new Date().toISOString(),
    updatedAt: conv.updatedAt || conv.createdAt || new Date().toISOString(),
    pinned: Boolean(conv.pinned),
    messages: Array.isArray(conv.messages) ? conv.messages : [],
  };
}

function loadInitialConversations(saveHistory) {
  if (!saveHistory) return [createEmptyConversation()];
  try {
    const raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem(LEGACY_KEY);
    if (!raw) return [createEmptyConversation()];
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) {
      return parsed.map(normalizeConversation);
    }
    return [createEmptyConversation()];
  } catch {
    return [createEmptyConversation()];
  }
}

export function useConversations(saveHistory = true) {
  const [conversations, setConversations] = useState(() =>
    loadInitialConversations(saveHistory)
  );
  const [activeId, setActiveId] = useState(() => {
    const init = loadInitialConversations(saveHistory);
    return init[0]?.id;
  });

  useEffect(() => {
    try {
      if (saveHistory) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations));
      } else {
        localStorage.removeItem(STORAGE_KEY);
        localStorage.removeItem(LEGACY_KEY);
      }
    } catch {
      // Ignore storage quota issues
    }
  }, [conversations, saveHistory]);

  const activeConversation =
    conversations.find((c) => c.id === activeId) || conversations[0];

  const startNewConversation = useCallback(() => {
    const existingEmpty = conversations.find((c) => c.messages.length === 0);
    if (existingEmpty) {
      setActiveId(existingEmpty.id);
      return existingEmpty.id;
    }
    const fresh = createEmptyConversation();
    setConversations((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    return fresh.id;
  }, [conversations]);

  const appendMessage = useCallback((conversationId, message) => {
    const now = new Date().toISOString();
    setConversations((prev) =>
      prev.map((conv) => {
        if (conv.id !== conversationId) return conv;
        const nextMessages = [...conv.messages, message];
        const isFirstUser =
          conv.messages.every((m) => m.role !== 'user') && message.role === 'user';
        return {
          ...conv,
          title: isFirstUser ? generateTitleFromMessage(message.content) : conv.title,
          updatedAt: now,
          messages: nextMessages,
        };
      })
    );
  }, []);

  const replaceMessage = useCallback((conversationId, messageId, updater) => {
    setConversations((prev) =>
      prev.map((conv) => {
        if (conv.id !== conversationId) return conv;
        return {
          ...conv,
          messages: conv.messages.map((msg) =>
            msg.id === messageId ? updater(msg) : msg
          ),
        };
      })
    );
  }, []);

  const truncateFromMessage = useCallback(
    (conversationId, messageId, replacementMessage) => {
      const now = new Date().toISOString();
      setConversations((prev) =>
        prev.map((conv) => {
          if (conv.id !== conversationId) return conv;
          const idx = conv.messages.findIndex((m) => m.id === messageId);
          if (idx === -1) return conv;
          const prefix = conv.messages.slice(0, idx);
          const nextMessages = replacementMessage
            ? [...prefix, replacementMessage]
            : prefix;
          const nextTitle =
            idx === 0 && replacementMessage?.role === 'user'
              ? generateTitleFromMessage(replacementMessage.content)
              : conv.title;
          return {
            ...conv,
            title: nextTitle,
            updatedAt: now,
            messages: nextMessages,
          };
        })
      );
    },
    []
  );

  const renameConversation = useCallback((id, newTitle) => {
    const cleaned = newTitle.trim();
    if (!cleaned) return;
    setConversations((prev) =>
      prev.map((conv) => (conv.id === id ? { ...conv, title: cleaned } : conv))
    );
  }, []);

  const togglePinConversation = useCallback((id) => {
    setConversations((prev) =>
      prev.map((conv) => (conv.id === id ? { ...conv, pinned: !conv.pinned } : conv))
    );
  }, []);

  const clearConversationMessages = useCallback((id) => {
    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === id
          ? {
              ...conv,
              title: 'New chat',
              updatedAt: new Date().toISOString(),
              messages: [],
            }
          : conv
      )
    );
  }, []);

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

  const clearAllConversations = useCallback(() => {
    const fresh = createEmptyConversation();
    setConversations([fresh]);
    setActiveId(fresh.id);
    try {
      localStorage.removeItem(STORAGE_KEY);
      localStorage.removeItem(LEGACY_KEY);
    } catch {
      // Ignore
    }
  }, []);

  return {
    conversations,
    activeConversation,
    activeId: activeConversation?.id,
    setActiveId,
    startNewConversation,
    appendMessage,
    replaceMessage,
    truncateFromMessage,
    renameConversation,
    togglePinConversation,
    clearConversationMessages,
    deleteConversation,
    clearAllConversations,
  };
}
