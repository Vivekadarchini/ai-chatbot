import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles } from 'lucide-react';
import Sidebar from '../components/Sidebar';
import Header from '../components/Header';
import WelcomeScreen from '../components/WelcomeScreen';
import MessageBubble from '../components/MessageBubble';
import ChatInput from '../components/ChatInput';
import DocumentModal from '../components/DocumentModal';
import { useConversations } from '../hooks/useConversations';
import {
  checkHealth,
  fetchDocumentById,
  fetchDocuments,
  sendChatQuestion,
} from '../services/api';

export default function ChatPage() {
  const {
    conversations,
    activeConversation,
    activeId,
    setActiveId,
    startNewConversation,
    appendMessage,
    clearActiveConversation,
    deleteConversation,
  } = useConversations();

  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);

  // Document preview modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [docLoading, setDocLoading] = useState(false);
  const [docError, setDocError] = useState('');

  const bottomRef = useRef(null);

  const loadMeta = useCallback(async () => {
    try {
      const [h, docs] = await Promise.all([checkHealth(), fetchDocuments()]);
      setHealth(h);
      setDocuments(docs);
    } catch {
      setHealth({ status: 'offline' });
    }
  }, []);

  useEffect(() => {
    loadMeta();
    const timer = setInterval(async () => {
      try {
        const h = await checkHealth();
        setHealth(h);
      } catch {
        setHealth({ status: 'offline' });
      }
    }, 30000);
    return () => clearInterval(timer);
  }, [loadMeta]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeConversation?.messages?.length, sending]);

  const handlePreviewDocument = useCallback(async (documentId) => {
    setModalOpen(true);
    setDocLoading(true);
    setDocError('');
    try {
      const detail = await fetchDocumentById(documentId);
      setSelectedDoc(detail);
    } catch {
      setDocError('Unable to load this document. Please check that the backend is running.');
    } finally {
      setDocLoading(false);
    }
  }, []);

  const handleOpenKnowledgeBase = useCallback(() => {
    if (documents.length > 0) {
      handlePreviewDocument(documents[0].document_id);
    } else {
      setModalOpen(true);
      setSelectedDoc(null);
      setDocError('No documents available. Verify the backend connection.');
    }
  }, [documents, handlePreviewDocument]);

  const handleSend = useCallback(
    async (questionOverride) => {
      const text = (questionOverride ?? input).trim();
      if (!text || sending || !activeId) return;

      if (!questionOverride) setInput('');
      appendMessage(activeId, {
        id: `u_${Date.now()}`,
        role: 'user',
        content: text,
      });

      setSending(true);
      try {
        const data = await sendChatQuestion(text);
        appendMessage(activeId, {
          id: `a_${Date.now()}`,
          role: 'assistant',
          content: data.answer,
          sources: data.sources,
          status: data.status,
          language: data.language,
          validation: data.validation,
          generation_mode: data.generation_mode,
          warning: data.warning,
          response_time_ms: data.response_time_ms,
        });
      } catch (err) {
        const detail =
          err?.response?.data?.detail ||
          'Could not reach the EduAssist AI backend. Please verify that FastAPI is running on port 8000.';
        appendMessage(activeId, {
          id: `e_${Date.now()}`,
          role: 'assistant',
          content: typeof detail === 'string' ? detail : 'Request failed. Please try again.',
          isError: true,
        });
      } finally {
        setSending(false);
      }
    },
    [activeId, appendMessage, input, sending]
  );

  const messages = activeConversation?.messages || [];

  return (
    <div className="flex h-full w-full overflow-hidden bg-surface-soft">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelectConversation={setActiveId}
        onNewConversation={startNewConversation}
        onDeleteConversation={deleteConversation}
        onClearConversation={clearActiveConversation}
        documents={documents}
        onPreviewDocument={handlePreviewDocument}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        hasMessages={messages.length > 0}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          health={health}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
          onOpenKnowledgeBase={handleOpenKnowledgeBase}
        />

        <main className="flex flex-1 flex-col overflow-y-auto">
          {messages.length === 0 ? (
            <WelcomeScreen onAsk={handleSend} />
          ) : (
            <div className="mx-auto flex w-full max-w-[780px] flex-1 flex-col gap-5 px-4 py-6 sm:px-6">
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  onPreviewDocument={handlePreviewDocument}
                />
              ))}

              {sending && (
                <motion.div
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex items-start gap-3"
                >
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[11px] border border-primary/15 bg-primary-light text-primary">
                    <Sparkles className="h-4 w-4" />
                  </div>
                  <div className="flex items-center gap-2 rounded-[18px] rounded-tl-[6px] border border-line bg-surface px-4 py-3 text-[13.5px] text-muted shadow-violet-sm">
                    <span className="flex gap-1">
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.2s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.1s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary" />
                    </span>
                    Searching policy documents...
                  </div>
                </motion.div>
              )}

              <div ref={bottomRef} />
            </div>
          )}
        </main>

        <ChatInput
          value={input}
          onChange={setInput}
          onSend={() => handleSend()}
          disabled={sending}
        />
      </div>

      <DocumentModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        documents={documents}
        selectedDoc={selectedDoc}
        loading={docLoading}
        error={docError}
        onSelectDoc={handlePreviewDocument}
      />
    </div>
  );
}
