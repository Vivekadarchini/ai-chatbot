import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FileCheck2,
  Globe,
  MessageSquarePlus,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';

const HELP_ITEMS = [
  {
    icon: Sparkles,
    title: 'What can I ask?',
    body: 'Ask about Explorer and Family learning plans, monthly pricing, refund eligibility, cancellation rules, mentorship availability, and supported devices.',
  },
  {
    icon: MessageSquarePlus,
    title: 'Starting a new conversation',
    body: 'Select "New Chat" in the left sidebar anytime to start a fresh topic. You can also ask follow-up questions in the same chat.',
  },
  {
    icon: FileCheck2,
    title: 'Viewing policy sources',
    body: 'Below each answer, tap the "View source" chip to see the exact policy excerpt supporting that response.',
  },
  {
    icon: Globe,
    title: 'Changing language',
    body: 'Use the language selector in the top header or Settings to switch between Auto Detect, English, and தமிழ் (Tamil).',
  },
  {
    icon: Trash2,
    title: 'Deleting conversation history',
    body: 'Use the three-dot menu beside any conversation to delete it, or open Settings to clear all saved chats from your browser.',
  },
];

export default function HelpModal({ open, onClose }) {
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-ink/25 backdrop-blur-[1px]"
            onClick={onClose}
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.18 }}
            className="relative z-10 flex max-h-[88dvh] w-full max-w-[500px] flex-col overflow-hidden rounded-[20px] border border-line bg-surface shadow-soft"
          >
            <div className="flex items-center justify-between border-b border-line px-5 py-4">
              <h3 className="text-[16px] font-semibold text-ink">
                Help &amp; Support
              </h3>
              <button
                type="button"
                onClick={onClose}
                className="flex h-8 w-8 items-center justify-center rounded-[10px] text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
                aria-label="Close help"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
              {HELP_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.title}
                    className="flex items-start gap-3 rounded-[14px] border border-line bg-sidebar p-3.5"
                  >
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] bg-primary-selected text-primary">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <h4 className="text-[13.5px] font-semibold text-ink">
                        {item.title}
                      </h4>
                      <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted">
                        {item.body}
                      </p>
                    </div>
                  </div>
                );
              })}

              <p className="pt-1 text-center text-[12px] text-muted">
                All answers are generated strictly from our current learning policies.
              </p>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
