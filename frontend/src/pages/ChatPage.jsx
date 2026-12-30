import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowDown } from 'lucide-react';
import BrandLogo from '../components/BrandLogo';
import Sidebar from '../components/Sidebar';
import Header from '../components/Header';
import WelcomeScreen from '../components/WelcomeScreen';
import MessageBubble from '../components/MessageBubble';
import ChatInput from '../components/ChatInput';
import SettingsModal from '../components/SettingsModal';
import HelpModal from '../components/HelpModal';
import { useConversations } from '../hooks/useConversations';
import { useSettings } from '../hooks/useSettings';
import { sendChatQuestion } from '../services/api';

const FONT_SIZE_MAP = {
  small: 'text-[13.5px]',
  medium: 'text-[14.5px]',
  large: 'text-[16px]',
};

const FRIENDLY_ERROR = 'Something went wrong. Please try again.';

export default function ChatPage() {
  const { settings, updateSetting } = useSettings();
  const {
    conversations,
    activeConversation,
    activeId,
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
  } = useConversations(settings.saveHistory);

  // Per-conversation unsent drafts
  const [drafts, setDrafts] = useState({});
  const [sending, setSending] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [showScrollBottom, setShowScrollBottom] = useState(false);

  const abortRef = useRef(null);
  const scrollContainerRef = useRef(null);
  const bottomRef = useRef(null);
  const inFlightRef = useRef(false);

  const currentInput = (activeId && drafts[activeId]) || '';

  const setCurrentInput = useCallback(
    (value) => {
      if (!activeId) return;
      setDrafts((prev) => ({ ...prev, [activeId]: value }));
    },
    [activeId]
  );

  // Cleanup any pending request on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const messages = activeConversation?.messages || [];

  const scrollToBottom = useCallback((behavior = 'smooth') => {
    bottomRef.current?.scrollIntoView({ behavior });
  }, []);

  useEffect(() => {
    scrollToBottom('smooth');
  }, [messages.length, sending, scrollToBottom]);

  const handleScroll = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight;
    setShowScrollBottom(distance > 140);
  }, []);

  const buildHistoryPayload = useCallback((msgs) => {
    return msgs
      .filter((m) => !m.isError && (m.role === 'user' || m.role === 'assistant'))
      .slice(-6)
      .map((m) => ({
        role: m.role,
        content: m.content.slice(0, 1200),
      }));
  }, []);

  const executeQuestion = useCallback(
    async ({ conversationId, question, historyMessages }) => {
      if (inFlightRef.current) return;
      inFlightRef.current = true;
      setSending(true);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const data = await sendChatQuestion({
          question,
          history: buildHistoryPayload(historyMessages),
          preferredLanguage: settings.language,
          conversationId,
          signal: controller.signal,
        });

        appendMessage(conversationId, {
          id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          role: 'assistant',
          content: data.answer,
          sources: Array.isArray(data.sources) ? data.sources : [],
          status: data.status,
          language: data.language,
          feedback: null,
        });
      } catch (err) {
        if (err?.name === 'CanceledError' || err?.code === 'ERR_CANCELED') {
          appendMessage(conversationId, {
            id: `s_${Date.now()}`,
            role: 'assistant',
            content: 'Response stopped.',
            sources: [],
            feedback: null,
          });
        } else {
          appendMessage(conversationId, {
            id: `e_${Date.now()}`,
            role: 'assistant',
            content: FRIENDLY_ERROR,
            isError: true,
            retryQuestion: question,
          });
        }
      } finally {
        abortRef.current = null;
        inFlightRef.current = false;
        setSending(false);
      }
    },
    [appendMessage, buildHistoryPayload, settings.language]
  );

  const handleStop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const handleSend = useCallback(
    async (questionOverride) => {
      if (!activeId || sending || inFlightRef.current) return;
      const text = (questionOverride ?? currentInput).trim();
      if (!text) return;

      if (!questionOverride) {
        setDrafts((prev) => ({ ...prev, [activeId]: '' }));
      }

      const userMsg = {
        id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role: 'user',
        content: text,
      };
      const priorHistory = messages;
      appendMessage(activeId, userMsg);

      await executeQuestion({
        conversationId: activeId,
        question: text,
        historyMessages: priorHistory,
      });
    },
    [activeId, appendMessage, currentInput, executeQuestion, messages, sending]
  );

  const handleEditUserMessage = useCallback(
    async (messageId, newContent) => {
      if (!activeId || sending || inFlightRef.current) return;
      const idx = messages.findIndex((m) => m.id === messageId);
      if (idx === -1) return;

      const updatedUserMsg = {
        id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        role: 'user',
        content: newContent,
      };
      const priorHistory = messages.slice(0, idx);
      truncateFromMessage(activeId, messageId, updatedUserMsg);

      await executeQuestion({
        conversationId: activeId,
        question: newContent,
        historyMessages: priorHistory,
      });
    },
    [activeId, executeQuestion, messages, sending, truncateFromMessage]
  );

  const handleRegenerate = useCallback(
    async (assistantMessageId) => {
      if (!activeId || sending || inFlightRef.current) return;
      const idx = messages.findIndex((m) => m.id === assistantMessageId);
      if (idx <= 0) return;

      // Find the preceding user message
      let userIdx = idx - 1;
      while (userIdx >= 0 && messages[userIdx].role !== 'user') {
        userIdx -= 1;
      }
      if (userIdx < 0) return;

      const question = messages[userIdx].content;
      const priorHistory = messages.slice(0, userIdx);
      truncateFromMessage(activeId, assistantMessageId, null);

      await executeQuestion({
        conversationId: activeId,
        question,
        historyMessages: priorHistory,
      });
    },
    [activeId, executeQuestion, messages, sending, truncateFromMessage]
  );

  const handleRetry = useCallback(
    async (errorMessageId) => {
      if (!activeId || sending || inFlightRef.current) return;
      const idx = messages.findIndex((m) => m.id === errorMessageId);
      if (idx === -1) return;

      const errMsg = messages[idx];
      let userIdx = idx - 1;
      while (userIdx >= 0 && messages[userIdx].role !== 'user') {
        userIdx -= 1;
      }
      const question = errMsg.retryQuestion || messages[userIdx]?.content;
      if (!question) return;

      const priorHistory = userIdx >= 0 ? messages.slice(0, userIdx) : [];
      truncateFromMessage(activeId, errorMessageId, null);

      await executeQuestion({
        conversationId: activeId,
        question,
        historyMessages: priorHistory,
      });
    },
    [activeId, executeQuestion, messages, sending, truncateFromMessage]
  );

  const handleFeedback = useCallback(
    (messageId, feedback) => {
      if (!activeId) return;
      replaceMessage(activeId, messageId, (msg) => ({ ...msg, feedback }));
    },
    [activeId, replaceMessage]
  );

  const fontSizeClass = useMemo(
    () => FONT_SIZE_MAP[settings.fontSize] || FONT_SIZE_MAP.medium,
    [settings.fontSize]
  );
  const compact = settings.spacing === 'compact';

  return (
    <div className="flex h-full w-full overflow-hidden bg-surface">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelectConversation={setActiveId}
        onNewConversation={startNewConversation}
        onRenameConversation={renameConversation}
        onTogglePinConversation={togglePinConversation}
        onDeleteConversation={deleteConversation}
        onOpenSettings={() => setSettingsOpen(true)}
        onOpenHelp={() => setHelpOpen(true)}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((p) => !p)}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
      />

      <div className="relative flex min-w-0 flex-1 flex-col bg-surface">
        <Header
          conversation={activeConversation}
          language={settings.language}
          onChangeLanguage={(lang) => updateSetting('language', lang)}
          sidebarCollapsed={sidebarCollapsed}
          onToggleSidebar={() => setSidebarCollapsed((p) => !p)}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
          onRenameConversation={renameConversation}
          onTogglePinConversation={togglePinConversation}
          onClearMessages={clearConversationMessages}
          onDeleteConversation={deleteConversation}
        />

        <main
          ref={scrollContainerRef}
          onScroll={handleScroll}
          className="relative flex flex-1 flex-col overflow-y-auto overflow-x-hidden"
        >
          {messages.length === 0 ? (
            <WelcomeScreen onAsk={handleSend} />
          ) : (
            <div
              className={`mx-auto flex w-full max-w-[780px] flex-1 flex-col px-3.5 sm:px-6 ${
                compact ? 'gap-3 py-4' : 'gap-5 py-6'
              }`}
            >
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  fontSizeClass={fontSizeClass}
                  compact={compact}
                  onEditUserMessage={handleEditUserMessage}
                  onRegenerate={handleRegenerate}
                  onFeedback={handleFeedback}
                  onRetry={handleRetry}
                  disableActions={sending}
                />
              ))}

              {sending && (
                <motion.div
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex items-start gap-3"
                >
                  <BrandLogo size="sm" />
                  <div className="flex items-center gap-1.5 rounded-[18px] rounded-tl-[6px] border border-line bg-surface px-4 py-3.5 shadow-card">
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.25s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.12s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary" />
                  </div>
                </motion.div>
              )}

              <div ref={bottomRef} />
            </div>
          )}
        </main>

        {/* Floating scroll-to-bottom button */}
        {showScrollBottom && messages.length > 0 && (
          <button
            type="button"
            onClick={() => scrollToBottom('smooth')}
            className="absolute bottom-[106px] right-5 sm:right-8 z-20 flex h-9 w-9 items-center justify-center rounded-full border border-line bg-surface text-primary shadow-soft hover:bg-primary-light transition-colors"
            aria-label="Scroll to bottom"
          >
            <ArrowDown className="h-4 w-4" />
          </button>
        )}

        <ChatInput
          value={currentInput}
          onChange={setCurrentInput}
          onSend={() => handleSend()}
          onStop={handleStop}
          sending={sending}
          enterToSend={settings.enterToSend}
        />
      </div>

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onUpdateSetting={updateSetting}
        onClearAllConversations={() => {
          clearAllConversations();
          setDrafts({});
        }}
      />

      <HelpModal open={helpOpen} onClose={() => setHelpOpen(false)} />
    </div>
  );
}
