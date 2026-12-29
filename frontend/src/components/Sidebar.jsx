import React from 'react';
import {
  FileText,
  MessageSquare,
  Plus,
  Trash2,
  X,
} from 'lucide-react';

function BookLogo() {
  return (
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-primary text-white shadow-violet-sm">
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <path
          d="M4 6.5C4 5.67 4.67 5 5.5 5H10.5C11.33 5 12 5.67 12 6.5V19C12 18.17 11.33 17.5 10.5 17.5H5.5C4.67 17.5 4 16.83 4 16V6.5Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <path
          d="M20 6.5C20 5.67 19.33 5 18.5 5H13.5C12.67 5 12 5.67 12 6.5V19C12 18.17 12.67 17.5 13.5 17.5H18.5C19.33 17.5 20 16.83 20 16V6.5Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}

export default function Sidebar({
  conversations,
  activeId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  onClearConversation,
  documents,
  onPreviewDocument,
  mobileOpen,
  onCloseMobile,
  hasMessages,
}) {
  const sidebarBody = (
    <div className="flex h-full flex-col bg-surface border-r border-line">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-line">
        <div className="flex items-center gap-2.5 min-w-0">
          <BookLogo />
          <div className="min-w-0">
            <p className="text-[15px] font-semibold leading-tight text-ink truncate">
              EduAssist AI
            </p>
            <p className="text-[11px] text-muted truncate">
              Parent Assistant
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          className="lg:hidden rounded-lg p-1.5 text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
          aria-label="Close sidebar"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* New conversation */}
      <div className="px-3.5 pt-4 pb-3">
        <button
          type="button"
          onClick={() => {
            onNewConversation();
            onCloseMobile();
          }}
          className="flex w-full items-center justify-center gap-2 rounded-[14px] bg-primary px-4 py-2.5 text-[13.5px] font-medium text-white shadow-violet-sm hover:bg-primary-hover transition-colors"
        >
          <Plus className="h-4 w-4" />
          New Conversation
        </button>
      </div>

      {/* Scrollable middle */}
      <div className="flex-1 overflow-y-auto px-3.5 pb-4 space-y-6">
        {/* Conversation History */}
        <section>
          <div className="flex items-center justify-between px-1.5 mb-2">
            <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">
              Conversations
            </h2>
            {hasMessages && (
              <button
                type="button"
                onClick={onClearConversation}
                className="text-[11px] font-medium text-primary hover:text-primary-hover transition-colors"
              >
                Clear
              </button>
            )}
          </div>
          <div className="space-y-1">
            {conversations.map((conv) => {
              const isActive = conv.id === activeId;
              return (
                <div
                  key={conv.id}
                  className={`group flex items-center gap-2 rounded-[12px] px-2.5 py-2 text-[13px] transition-colors cursor-pointer ${
                    isActive
                      ? 'bg-primary-light text-primary-deep font-medium'
                      : 'text-ink/80 hover:bg-surface-soft'
                  }`}
                  onClick={() => {
                    onSelectConversation(conv.id);
                    onCloseMobile();
                  }}
                >
                  <MessageSquare
                    className={`h-3.5 w-3.5 shrink-0 ${
                      isActive ? 'text-primary' : 'text-muted'
                    }`}
                  />
                  <span className="flex-1 truncate">{conv.title}</span>
                  {conversations.length > 1 && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteConversation(conv.id);
                      }}
                      className="opacity-0 group-hover:opacity-100 rounded p-0.5 text-muted hover:text-primary-deep transition-opacity"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </section>

        {/* Knowledge Base */}
        <section>
          <div className="flex items-center justify-between px-1.5 mb-2">
            <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">
              Knowledge Base
            </h2>
            <span className="rounded-full bg-primary-light px-2 py-0.5 text-[10px] font-semibold text-primary-deep">
              {documents.length}
            </span>
          </div>
          <div className="space-y-1">
            {documents.map((doc) => (
              <button
                key={doc.document_id}
                type="button"
                onClick={() => {
                  onPreviewDocument(doc.document_id);
                  onCloseMobile();
                }}
                className="flex w-full items-start gap-2.5 rounded-[12px] px-2.5 py-2 text-left hover:bg-surface-soft transition-colors group"
              >
                <FileText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                <div className="min-w-0 flex-1">
                  <p className="text-[12.5px] font-medium text-ink truncate group-hover:text-primary-deep">
                    {doc.title}
                  </p>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    <span className="text-[11px] text-muted truncate">
                      {doc.effective_date || 'Policy'}
                    </span>
                    {doc.is_superseded && (
                      <span className="rounded bg-primary-light px-1.5 py-[1px] text-[10px] font-medium text-primary-deep">
                        Archived
                      </span>
                    )}
                  </div>
                </div>
              </button>
            ))}
          </div>
        </section>
      </div>

      {/* Footer note */}
      <div className="border-t border-line px-4 py-3">
        <button
          type="button"
          onClick={onClearConversation}
          disabled={!hasMessages}
          className="flex w-full items-center justify-center gap-1.5 rounded-[12px] border border-line px-3 py-2 text-[12.5px] font-medium text-muted hover:border-primary/30 hover:bg-surface-soft hover:text-primary-deep disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Clear conversation
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-[272px] shrink-0 h-full">
        {sidebarBody}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-ink/20 backdrop-blur-[2px]"
            onClick={onCloseMobile}
          />
          <aside className="relative z-50 w-[280px] max-w-[85vw] h-full shadow-violet">
            {sidebarBody}
          </aside>
        </div>
      )}
    </>
  );
}
