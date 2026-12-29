import React from 'react';
import { motion } from 'framer-motion';
import {
  CreditCard,
  RotateCcw,
  Smartphone,
  Users,
} from 'lucide-react';

const SUGGESTIONS = [
  {
    title: 'Plans & Pricing',
    question: 'How much is the Explorer plan?',
    icon: CreditCard,
  },
  {
    title: 'Refund Policy',
    question: 'Can I get a refund after 5 days?',
    icon: RotateCcw,
  },
  {
    title: 'Mentorship',
    question: 'Is my child eligible for mentorship?',
    icon: Users,
  },
  {
    title: 'Device Support',
    question: 'Can I download lessons offline?',
    icon: Smartphone,
  },
];

export default function WelcomeScreen({ onAsk }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: 'easeOut' }}
      className="mx-auto flex w-full max-w-[740px] flex-1 flex-col items-center justify-center px-4 py-10"
    >
      <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-[16px] bg-primary-light text-primary shadow-violet-sm">
        <svg
          width="24"
          height="24"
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

      <h2 className="text-center text-[26px] sm:text-[32px] font-semibold tracking-tight text-ink">
        How can I help you today?
      </h2>
      <p className="mt-2.5 max-w-[460px] text-center text-[14.5px] leading-relaxed text-muted">
        Get reliable answers about plans, payments,
        mentorship and device support.
      </p>

      <div className="mt-9 grid w-full grid-cols-1 gap-3.5 sm:grid-cols-2">
        {SUGGESTIONS.map((item) => {
          const Icon = item.icon;
          return (
            <motion.button
              key={item.title}
              type="button"
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.99 }}
              onClick={() => onAsk(item.question)}
              className="group flex flex-col items-start gap-2.5 rounded-[16px] border border-line bg-surface p-4 text-left shadow-violet-sm hover:border-primary/40 hover:bg-surface-soft transition-colors"
            >
              <div className="flex h-9 w-9 items-center justify-center rounded-[12px] border border-primary-light bg-surface-soft text-primary group-hover:bg-primary-light transition-colors">
                <Icon className="h-[18px] w-[18px]" strokeWidth={1.8} />
              </div>
              <div>
                <p className="text-[14px] font-semibold text-ink">
                  {item.title}
                </p>
                <p className="mt-0.5 text-[13px] text-muted">
                  &ldquo;{item.question}&rdquo;
                </p>
              </div>
            </motion.button>
          );
        })}
      </div>
    </motion.div>
  );
}
