import React, { useEffect, useRef } from 'react';
import { ArrowUp, Square, X } from 'lucide-react';

export default function ChatInput({
  value,
  onChange,
  onSend,
  onStop,
  sending,
  enterToSend = true,
}) {
  const textareaRef = useRef(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 150)}px`;
  }, [value]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && enterToSend) {
      e.preventDefault();
      if (value.trim() && !sending) {
        onSend();
      }
    }
  };

  return (
    <div className="shrink-0 bg-surface px-3.5 pt-2 sm:px-6 safe-bottom">
      <div className="mx-auto max-w-[780px]">
        <div className="flex items-end gap-2 rounded-[20px] border border-primary/25 bg-surface p-2 pl-4 shadow-floating focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/15 transition-all">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question in English or Tamil..."
            aria-label="Ask a question in English or Tamil"
            className="max-h-[150px] min-h-[38px] flex-1 resize-none bg-transparent py-2 text-[14.5px] leading-relaxed text-ink placeholder:text-muted/80 focus:outline-none"
          />

          {value && !sending && (
            <button
              type="button"
              onClick={() => onChange('')}
              className="mb-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
              aria-label="Clear typed text"
              title="Clear"
            >
              <X className="h-4 w-4" />
            </button>
          )}

          {sending ? (
            <button
              type="button"
              onClick={onStop}
              className="mb-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-primary text-white hover:bg-primary-hover transition-colors"
              aria-label="Stop generating"
              title="Stop generating"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onSend}
              disabled={!value.trim()}
              className="mb-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-primary text-white shadow-card hover:bg-primary-hover disabled:bg-primary-selected disabled:text-primary/40 disabled:shadow-none transition-colors"
              aria-label="Send message"
              title="Send"
            >
              <ArrowUp className="h-4 w-4" strokeWidth={2.2} />
            </button>
          )}
        </div>

        <p className="mt-2 text-center text-[11.5px] text-muted">
          Answers are based on our learning policies.
        </p>
      </div>
    </div>
  );
}
