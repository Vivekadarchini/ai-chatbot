import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Calendar, FileText, Loader2, X } from 'lucide-react';

export default function DocumentModal({
  open,
  onClose,
  documents,
  selectedDoc,
  loading,
  error,
  onSelectDoc,
}) {
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-ink/25 backdrop-blur-[2px]"
            onClick={onClose}
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.2 }}
            className="relative z-10 flex max-h-[82vh] w-full max-w-[680px] flex-col overflow-hidden rounded-[20px] border border-line bg-surface shadow-violet"
          >
            {/* Header */}
            <div className="flex items-center justify-between border-b border-line px-5 py-4">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[12px] bg-primary-light text-primary">
                  <FileText className="h-[18px] w-[18px]" />
                </div>
                <div className="min-w-0">
                  <h3 className="text-[15.5px] font-semibold text-ink truncate">
                    {selectedDoc ? selectedDoc.title : 'Knowledge Base'}
                  </h3>
                  <p className="text-[12px] text-muted truncate">
                    {selectedDoc
                      ? selectedDoc.filename
                      : `${documents.length} source policy documents`}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={onClose}
                className="rounded-[10px] p-2 text-muted hover:bg-surface-soft hover:text-primary-deep transition-colors"
                aria-label="Close document preview"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Document selector pills */}
            <div className="flex gap-2 overflow-x-auto border-b border-line bg-surface-soft px-5 py-3">
              {documents.map((doc) => {
                const active = selectedDoc?.document_id === doc.document_id;
                return (
                  <button
                    key={doc.document_id}
                    type="button"
                    onClick={() => onSelectDoc(doc.document_id)}
                    className={`shrink-0 rounded-full border px-3 py-1 text-[12px] font-medium transition-colors ${
                      active
                        ? 'border-primary bg-primary text-white'
                        : 'border-line bg-surface text-ink hover:border-primary/40 hover:text-primary-deep'
                    }`}
                  >
                    {doc.title}
                  </button>
                );
              })}
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto p-5">
              {loading ? (
                <div className="flex items-center justify-center gap-2 py-12 text-[14px] text-muted">
                  <Loader2 className="h-4 w-4 animate-spin text-primary" />
                  Loading document...
                </div>
              ) : error ? (
                <div className="rounded-[14px] border border-line bg-surface-soft p-4 text-[13.5px] text-muted">
                  {error}
                </div>
              ) : selectedDoc ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-primary-light px-2.5 py-1 text-[12px] font-medium text-primary-deep">
                      Document #{selectedDoc.document_id}
                    </span>
                    {selectedDoc.effective_date && (
                      <span className="inline-flex items-center gap-1 rounded-full border border-line bg-surface-soft px-2.5 py-1 text-[12px] text-muted">
                        <Calendar className="h-3 w-3 text-primary" />
                        Effective {selectedDoc.effective_date}
                      </span>
                    )}
                    {selectedDoc.is_superseded && (
                      <span className="rounded-full border border-primary/20 bg-primary-light/60 px-2.5 py-1 text-[12px] font-medium text-primary-deep">
                        Superseded by Document #{selectedDoc.superseded_by}
                      </span>
                    )}
                  </div>

                  <div className="rounded-[16px] border border-line bg-surface-soft p-5">
                    <pre className="whitespace-pre-wrap font-sans text-[14.5px] leading-relaxed text-ink">
                      {selectedDoc.content}
                    </pre>
                  </div>
                </div>
              ) : (
                <p className="py-8 text-center text-[13.5px] text-muted">
                  Select a document above to preview its original text.
                </p>
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
