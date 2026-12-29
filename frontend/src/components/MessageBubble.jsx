import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  FileText,
  ShieldCheck,
  Sparkles,
  AlertCircle,
} from 'lucide-react';

function isTamil(text) {
  return /[\u0B80-\u0BFF]/.test(text || '');
}

export default function MessageBubble({ message, onPreviewDocument }) {
  const [copied, setCopied] = useState(false);
  const [showEvidence, setShowEvidence] = useState(false);

  const isUser = message.role === 'user';
  const tamil = isTamil(message.content);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  if (isUser) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22 }}
        className="flex justify-end"
      >
        <div
          className={`max-w-[85%] sm:max-w-[75%] rounded-[18px] rounded-br-[6px] bg-primary px-4 py-3 text-[14.5px] leading-relaxed text-white shadow-violet-sm whitespace-pre-wrap ${
            tamil ? 'tamil-text' : ''
          }`}
        >
          {message.content}
        </div>
      </motion.div>
    );
  }

  const sources = message.sources || [];
  const validation = message.validation;
  const isError = message.isError;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="flex items-start gap-3"
    >
      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[11px] bg-primary-light text-primary border border-primary/15">
        {isError ? (
          <AlertCircle className="h-4 w-4" />
        ) : (
          <Sparkles className="h-4 w-4" />
        )}
      </div>

      <div className="min-w-0 max-w-[88%] sm:max-w-[80%] flex-1">
        <div className="rounded-[18px] rounded-tl-[6px] border border-line bg-surface px-4 py-3.5 shadow-violet-sm">
          <p
            className={`text-[14.5px] leading-relaxed text-ink whitespace-pre-wrap ${
              tamil ? 'tamil-text' : ''
            }`}
          >
            {message.content}
          </p>

          {/* Source citation chips */}
          {sources.length > 0 && (
            <div className="mt-3.5 flex flex-wrap items-center gap-2 pt-3 border-t border-line">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                Sources
              </span>
              {sources.map((src) => (
                <button
                  key={`${src.document_id}-${src.filename}`}
                  type="button"
                  onClick={() => onPreviewDocument(src.document_id)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-primary/20 bg-primary-light/70 px-2.5 py-1 text-[12px] font-medium text-primary-deep hover:bg-primary-light transition-colors"
                >
                  <FileText className="h-3 w-3 shrink-0" />
                  <span>{src.title}</span>
                </button>
              ))}
            </div>
          )}

          {/* Subtle metadata / notice */}
          {validation?.injection_detected && (
            <div className="mt-2.5 inline-flex items-center gap-1.5 rounded-[10px] border border-primary/20 bg-surface-soft px-2.5 py-1 text-[11.5px] font-medium text-primary-deep">
              <ShieldCheck className="h-3.5 w-3.5 text-primary" />
              Instruction override ignored — answered strictly from policy documents
            </div>
          )}

          {message.warning && !isError && (
            <p className="mt-2 text-[11.5px] text-muted">
              Note: {message.warning}
            </p>
          )}

          {/* Actions row */}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 rounded-[9px] px-2 py-1 text-[12px] font-medium text-muted hover:bg-surface-soft hover:text-primary-deep transition-colors"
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

              {(sources.length > 0 || (validation?.policy_checks?.length ?? 0) > 0) && (
                <button
                  type="button"
                  onClick={() => setShowEvidence((prev) => !prev)}
                  className="inline-flex items-center gap-1 rounded-[9px] px-2 py-1 text-[12px] font-medium text-primary hover:bg-surface-soft transition-colors"
                >
                  {showEvidence ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  Supporting evidence
                </button>
              )}
            </div>

            {typeof message.response_time_ms === 'number' && !isError && (
              <span className="text-[11px] text-muted">
                {message.response_time_ms} ms
              </span>
            )}
          </div>

          {/* Expandable supporting evidence */}
          <AnimatePresence initial={false}>
            {showEvidence && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.2 }}
                className="overflow-hidden"
              >
                <div className="mt-3 space-y-2.5 rounded-[14px] border border-line bg-surface-soft p-3">
                  {sources.map((src) => (
                    <div
                      key={`ev-${src.document_id}`}
                      className="rounded-[10px] border border-line bg-surface p-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1 text-[12px]">
                        <span className="font-semibold text-ink">
                          Doc {src.document_id}: {src.title}
                        </span>
                        <span className="text-[11px] text-muted">
                          {src.effective_date ? `Effective ${src.effective_date}` : src.filename}
                          {src.score ? ` · Similarity ${src.score.toFixed(2)}` : ''}
                        </span>
                      </div>
                      <blockquote className="mt-1.5 border-l-2 border-primary pl-2.5 text-[12.5px] leading-relaxed text-ink/85">
                        &ldquo;{src.evidence}&rdquo;
                      </blockquote>
                    </div>
                  ))}

                  {validation?.version_resolution_note && (
                    <p className="text-[11.5px] text-primary-deep">
                      {validation.version_resolution_note}
                    </p>
                  )}

                  {validation?.policy_checks?.length > 0 && (
                    <div className="space-y-1 pt-1">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                        Policy checks
                      </p>
                      {validation.policy_checks.map((chk, idx) => (
                        <p key={idx} className="text-[12px] text-muted">
                          • {chk}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.div>
  );
}
