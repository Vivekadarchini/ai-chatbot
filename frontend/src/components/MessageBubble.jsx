import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { motion, AnimatePresence } from 'framer-motion';
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  FileText,
  Pencil,
  RefreshCw,
  RotateCcw,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react';
import BrandLogo from './BrandLogo';

const FRIENDLY_TITLE_MAP = {
  1: 'Plans & Pricing',
  2: 'January 2026 Pricing',
  3: 'Refund Policy',
  4: 'Mentorship Policy',
  5: 'Device Policy',
};

function getFriendlySourceLabel(src) {
  if (src?.display_title) return src.display_title;
  if (src?.document_id && FRIENDLY_TITLE_MAP[src.document_id]) {
    return FRIENDLY_TITLE_MAP[src.document_id];
  }
  return src?.title || 'Learning Policy';
}

function isTamil(text) {
  return /[\u0B80-\u0BFF]/.test(text || '');
}

export default function MessageBubble({
  message,
  fontSizeClass,
  compact,
  onEditUserMessage,
  onRegenerate,
  onFeedback,
  onRetry,
  disableActions,
}) {
  const [copied, setCopied] = useState(false);
  const [showSource, setShowSource] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(message.content);

  const isUser = message.role === 'user';
  const tamil = isTamil(message.content);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard unavailable
    }
  };

  const commitEdit = () => {
    const cleaned = draft.trim();
    if (!cleaned) return;
    setEditing(false);
    if (cleaned !== message.content) {
      onEditUserMessage(message.id, cleaned);
    }
  };

  if (isUser) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
        className="group flex flex-col items-end"
      >
        {editing ? (
          <div className="w-full max-w-[85%] sm:max-w-[75%] rounded-[18px] border border-primary bg-surface p-3 shadow-card">
            <textarea
              autoFocus
              rows={3}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  commitEdit();
                }
                if (e.key === 'Escape') {
                  setEditing(false);
                  setDraft(message.content);
                }
              }}
              className={`w-full resize-none bg-transparent text-ink focus:outline-none ${fontSizeClass} ${
                tamil ? 'tamil-text' : ''
              }`}
            />
            <div className="mt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setDraft(message.content);
                }}
                className="rounded-[9px] border border-line bg-surface px-3 py-1 text-[12px] font-medium text-muted hover:text-ink"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={commitEdit}
                disabled={!draft.trim()}
                className="rounded-[9px] bg-primary px-3 py-1 text-[12px] font-medium text-white hover:bg-primary-hover disabled:opacity-50"
              >
                Save &amp; resend
              </button>
            </div>
          </div>
        ) : (
          <>
            <div
              className={`max-w-[85%] sm:max-w-[74%] rounded-[18px] rounded-br-[6px] bg-primary text-white shadow-card whitespace-pre-wrap break-words ${
                compact ? 'px-3.5 py-2.5' : 'px-4 py-3'
              } ${fontSizeClass} ${tamil ? 'tamil-text' : 'leading-relaxed'}`}
            >
              {message.content}
            </div>

            <div className="mt-1 flex items-center gap-1 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100 transition-opacity">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex h-7 items-center gap-1 rounded-[8px] px-2 text-[11.5px] font-medium text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
                aria-label="Copy message"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-primary" /> : <Copy className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{copied ? 'Copied' : 'Copy'}</span>
              </button>
              <button
                type="button"
                disabled={disableActions}
                onClick={() => {
                  setDraft(message.content);
                  setEditing(true);
                }}
                className="inline-flex h-7 items-center gap-1 rounded-[8px] px-2 text-[11.5px] font-medium text-muted hover:bg-primary-light hover:text-primary-deep disabled:opacity-40 transition-colors"
                aria-label="Edit message"
              >
                <Pencil className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Edit</span>
              </button>
            </div>
          </>
        )}
      </motion.div>
    );
  }

  const sources = Array.isArray(message.sources) ? message.sources : [];
  const isError = Boolean(message.isError);
  const feedback = message.feedback || null; // 'helpful' | 'not_helpful' | null

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="flex items-start gap-3"
    >
      {isError ? (
        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] border border-primary/20 bg-primary-light text-primary">
          <AlertCircle className="h-4 w-4" />
        </div>
      ) : (
        <div className="mt-0.5">
          <BrandLogo size="sm" />
        </div>
      )}

      <div className="min-w-0 flex-1">
        <div
          className={`max-w-[96%] sm:max-w-[90%] rounded-[18px] rounded-tl-[6px] border border-line bg-surface shadow-card ${
            compact ? 'px-3.5 py-2.5' : 'px-4 py-3.5'
          }`}
        >
          <div
            className={`prose-edu text-ink break-words overflow-x-auto ${fontSizeClass} ${
              tamil ? 'tamil-text' : ''
            }`}
          >
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>

          {/* Retry button on network/request error */}
          {isError && onRetry && (
            <div className="mt-3">
              <button
                type="button"
                disabled={disableActions}
                onClick={() => onRetry(message.id)}
                className="inline-flex items-center gap-1.5 rounded-[10px] bg-primary px-3 py-1.5 text-[12.5px] font-medium text-white hover:bg-primary-hover disabled:opacity-50 transition-colors"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Retry
              </button>
            </div>
          )}

          {/* Parent-friendly expandable source citation chip(s) */}
          {!isError && sources.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2 pt-2.5 border-t border-line">
              {sources.map((src, idx) => (
                <button
                  key={`${getFriendlySourceLabel(src)}-${idx}`}
                  type="button"
                  onClick={() => setShowSource((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-primary/20 bg-primary-light px-2.5 py-1 text-[12px] font-medium text-primary-deep hover:bg-primary-selected transition-colors"
                  aria-expanded={showSource}
                >
                  <FileText className="h-3 w-3 shrink-0" />
                  <span>Source: {getFriendlySourceLabel(src)}</span>
                  {showSource ? (
                    <ChevronUp className="h-3 w-3 shrink-0" />
                  ) : (
                    <ChevronDown className="h-3 w-3 shrink-0" />
                  )}
                </button>
              ))}
            </div>
          )}

          <AnimatePresence initial={false}>
            {showSource && sources.length > 0 && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.18 }}
                className="overflow-hidden"
              >
                <div className="mt-2.5 space-y-2 rounded-[12px] border border-line bg-sidebar p-3">
                  {sources.map((src, idx) => (
                    <div key={`excerpt-${idx}`}>
                      <p className="text-[11.5px] font-semibold text-primary-deep">
                        {getFriendlySourceLabel(src)}
                      </p>
                      <blockquote className="mt-1 border-l-2 border-primary pl-2.5 text-[12.5px] leading-relaxed text-ink/85">
                        &ldquo;{src.evidence}&rdquo;
                      </blockquote>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Assistant action bar */}
          {!isError && (
            <div className="mt-2.5 flex flex-wrap items-center gap-1">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex h-7 items-center gap-1 rounded-[8px] px-2 text-[12px] font-medium text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
                aria-label="Copy answer"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-primary" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </>
                )}
              </button>

              <button
                type="button"
                disabled={disableActions}
                onClick={() => onRegenerate(message.id)}
                className="inline-flex h-7 items-center gap-1 rounded-[8px] px-2 text-[12px] font-medium text-muted hover:bg-primary-light hover:text-primary-deep disabled:opacity-40 transition-colors"
                aria-label="Regenerate response"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Regenerate
              </button>

              <button
                type="button"
                onClick={() =>
                  onFeedback(message.id, feedback === 'helpful' ? null : 'helpful')
                }
                className={`inline-flex h-7 w-7 items-center justify-center rounded-[8px] transition-colors ${
                  feedback === 'helpful'
                    ? 'bg-primary-selected text-primary-deep'
                    : 'text-muted hover:bg-primary-light hover:text-primary-deep'
                }`}
                aria-label="Helpful"
                title="Helpful"
              >
                <ThumbsUp className="h-3.5 w-3.5" />
              </button>

              <button
                type="button"
                onClick={() =>
                  onFeedback(
                    message.id,
                    feedback === 'not_helpful' ? null : 'not_helpful'
                  )
                }
                className={`inline-flex h-7 w-7 items-center justify-center rounded-[8px] transition-colors ${
                  feedback === 'not_helpful'
                    ? 'bg-primary-selected text-primary-deep'
                    : 'text-muted hover:bg-primary-light hover:text-primary-deep'
                }`}
                aria-label="Not helpful"
                title="Not helpful"
              >
                <ThumbsDown className="h-3.5 w-3.5" />
              </button>

              {sources.length > 0 && !showSource && (
                <button
                  type="button"
                  onClick={() => setShowSource(true)}
                  className="ml-auto inline-flex h-7 items-center rounded-[8px] px-2 text-[12px] font-medium text-primary hover:bg-primary-light transition-colors"
                >
                  View source
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
