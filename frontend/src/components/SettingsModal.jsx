import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Shield, Trash2, X } from 'lucide-react';

export default function SettingsModal({
  open,
  onClose,
  settings,
  onUpdateSetting,
  onClearAllConversations,
}) {
  const [confirmClear, setConfirmClear] = useState(false);

  const handleClose = () => {
    setConfirmClear(false);
    onClose();
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-ink/25 backdrop-blur-[1px]"
            onClick={handleClose}
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.18 }}
            className="relative z-10 flex max-h-[88dvh] w-full max-w-[500px] flex-col overflow-hidden rounded-[20px] border border-line bg-surface shadow-soft"
          >
            <div className="flex items-center justify-between border-b border-line px-5 py-4">
              <h3 className="text-[16px] font-semibold text-ink">Settings</h3>
              <button
                type="button"
                onClick={handleClose}
                className="flex h-8 w-8 items-center justify-center rounded-[10px] text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
                aria-label="Close settings"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
              {/* Appearance */}
              <section className="space-y-3">
                <h4 className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">
                  Appearance
                </h4>

                <div className="flex items-center justify-between gap-4">
                  <span className="text-[13.5px] text-ink">Message spacing</span>
                  <div className="flex rounded-[10px] border border-line bg-sidebar p-0.5">
                    {['comfortable', 'compact'].map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => onUpdateSetting('spacing', opt)}
                        className={`rounded-[8px] px-3 py-1 text-[12.5px] font-medium capitalize transition-colors ${
                          settings.spacing === opt
                            ? 'bg-primary text-white'
                            : 'text-muted hover:text-ink'
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between gap-4">
                  <span className="text-[13.5px] text-ink">Text size</span>
                  <div className="flex rounded-[10px] border border-line bg-sidebar p-0.5">
                    {['small', 'medium', 'large'].map((opt) => (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => onUpdateSetting('fontSize', opt)}
                        className={`rounded-[8px] px-3 py-1 text-[12.5px] font-medium capitalize transition-colors ${
                          settings.fontSize === opt
                            ? 'bg-primary text-white'
                            : 'text-muted hover:text-ink'
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                </div>
              </section>

              {/* Language */}
              <section className="space-y-2.5 border-t border-line pt-4">
                <h4 className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">
                  Language
                </h4>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { value: 'auto', label: 'Auto Detect' },
                    { value: 'en', label: 'English' },
                    { value: 'ta', label: 'தமிழ்' },
                  ].map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => onUpdateSetting('language', opt.value)}
                      className={`rounded-[10px] border px-2.5 py-2 text-[13px] font-medium transition-colors ${
                        settings.language === opt.value
                          ? 'border-primary bg-primary-selected text-primary-deep'
                          : 'border-line bg-surface text-ink hover:bg-primary-light'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </section>

              {/* Chat Preferences */}
              <section className="space-y-3 border-t border-line pt-4">
                <h4 className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">
                  Chat Preferences
                </h4>

                <label className="flex cursor-pointer items-center justify-between gap-4">
                  <div>
                    <p className="text-[13.5px] text-ink">Save chat history</p>
                    <p className="text-[12px] text-muted">
                      Keep conversations in this browser
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    checked={settings.saveHistory}
                    onChange={(e) =>
                      onUpdateSetting('saveHistory', e.target.checked)
                    }
                    className="h-4 w-4 accent-primary"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between gap-4">
                  <div>
                    <p className="text-[13.5px] text-ink">Enter to send</p>
                    <p className="text-[12px] text-muted">
                      Press Shift + Enter for a new line
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    checked={settings.enterToSend}
                    onChange={(e) =>
                      onUpdateSetting('enterToSend', e.target.checked)
                    }
                    className="h-4 w-4 accent-primary"
                  />
                </label>
              </section>

              {/* Privacy & Data */}
              <section className="space-y-3 border-t border-line pt-4">
                <h4 className="text-[11.5px] font-semibold uppercase tracking-wider text-muted">
                  Privacy
                </h4>

                <div className="flex items-start gap-2.5 rounded-[12px] border border-line bg-primary-light p-3 text-[12.5px] leading-relaxed text-ink/85">
                  <Shield className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                  <p>
                    Your chat history is stored locally in your browser and can
                    be deleted anytime. When you ask a question, it may be sent
                    to our secure AI service to generate an answer based on our
                    learning policies.
                  </p>
                </div>

                {confirmClear ? (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-[12px] border border-primary/30 bg-primary-selected/60 px-3.5 py-2.5">
                    <span className="text-[13px] font-medium text-ink">
                      Delete all saved conversations?
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => setConfirmClear(false)}
                        className="rounded-[9px] border border-line bg-surface px-3 py-1 text-[12.5px] font-medium text-muted hover:text-ink"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          onClearAllConversations();
                          setConfirmClear(false);
                          handleClose();
                        }}
                        className="rounded-[9px] bg-primary px-3 py-1 text-[12.5px] font-medium text-white hover:bg-primary-hover"
                      >
                        Confirm
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmClear(true)}
                    className="flex w-full items-center justify-center gap-2 rounded-[12px] border border-line bg-surface px-3.5 py-2 text-[13px] font-medium text-ink hover:border-primary/40 hover:bg-primary-light hover:text-primary-deep transition-colors"
                  >
                    <Trash2 className="h-4 w-4" />
                    Clear all conversations
                  </button>
                )}
              </section>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
