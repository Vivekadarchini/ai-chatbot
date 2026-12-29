import React, { useEffect, useRef } from 'react';
import { ArrowUp, X } from 'lucide-react';

export default function ChatInput({
  value,
  onChange,
  onSend,
  disabled,
}) {
  const textareaRef = useRef(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 150)}px`;
  }, [value]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (value.trim() && !disabled) {
        onSend();
      }
    }
  };

  return (
    <div className="shrink-0 bg-surface-soft px-4 pb-4 pt-2 sm:px-6">
      <div className="mx-auto max-w-[780px]">
        <div className="flex items-end gap-2 rounded-[18px] border border-line bg-surface p-2 pl-4 shadow-violet-sm focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/15 transition-all">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={disabled}
            placeholder="Ask a question in English or Tamil..."
            className="max-h-[150px] flex-1 resize-none bg-transparent py-2 text-[14.5px] leading-relaxed text-ink placeholder:text-muted/80 focus:outline-none disabled:opacity-60"
          />

          {value && (
            <button
              type="button"
              onClick={() => onChange('')}
              className="mb-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-muted hover:bg-surface-soft hover:text-primary-deep transition-colors"
              aria-label="Clear input"
            >
              <X className="h-4 w-4" />
            </button>
          )}

          <button
            type="button"
            onClick={onSend}
            disabled={disabled || !value.trim()}
            className="mb-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-primary text-white shadow-violet-sm hover:bg-primary-hover disabled:bg-primary-light disabled:text-primary/40 disabled:shadow-none transition-colors"
            aria-label="Send question"
          >
            <ArrowUp className="h-4 w-4" strokeWidth={2.2} />
          </button>
        </div>

        <p className="mt-2.5 text-center text-[12px] text-muted">
          Answers are based on the provided policy documents.
        </p>
      </div>
    </div>
  );
}
