import React from 'react';
import { BookOpen, Menu } from 'lucide-react';

export default function Header({
  health,
  onOpenMobileSidebar,
  onOpenKnowledgeBase,
}) {
  const isOnline = health?.status === 'ok';
  const modeLabel =
    health?.generation_mode === 'gemini'
      ? `Gemini`
      : health?.generation_mode === 'extractive_fallback'
      ? 'Grounded Fallback'
      : '';

  return (
    <header className="flex h-[68px] shrink-0 items-center justify-between border-b border-line bg-surface px-4 sm:px-6">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          className="lg:hidden rounded-[10px] border border-line p-2 text-ink hover:bg-surface-soft transition-colors"
          aria-label="Open menu"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div className="min-w-0">
          <h1 className="text-[16px] sm:text-[17px] font-semibold tracking-tight text-ink truncate">
            EduAssist AI
          </h1>
          <p className="text-[12px] text-muted truncate">
            Parent Document Assistant
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
        {/* Live backend connection status */}
        <div
          className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-[12px] font-medium ${
            isOnline
              ? 'border-primary/20 bg-surface-soft text-primary-deep'
              : 'border-line bg-surface text-muted'
          }`}
          title={
            health
              ? `${health.documents_loaded} documents · Embeddings: ${health.embedding_backend} · Generation: ${health.generation_mode}`
              : 'Checking backend availability'
          }
        >
          <span
            className={`h-2 w-2 rounded-full ${
              isOnline ? 'bg-primary' : 'bg-slate-300'
            }`}
          />
          <span className="hidden sm:inline">
            {isOnline ? 'Connected' : 'Offline'}
          </span>
          {isOnline && modeLabel && (
            <span className="hidden md:inline text-muted font-normal">
              · {modeLabel}
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={onOpenKnowledgeBase}
          className="flex items-center gap-1.5 rounded-[12px] border border-line bg-surface px-3 py-1.5 text-[12.5px] font-medium text-ink hover:border-primary/40 hover:bg-surface-soft hover:text-primary-deep transition-colors"
        >
          <BookOpen className="h-4 w-4 text-primary" />
          <span className="hidden sm:inline">Knowledge Base</span>
        </button>
      </div>
    </header>
  );
}
