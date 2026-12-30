import React from 'react';
import { motion } from 'framer-motion';
import {
  CreditCard,
  RotateCcw,
  Smartphone,
  Users,
} from 'lucide-react';
import BrandLogo from './BrandLogo';

const SUGGESTIONS = [
  {
    title: 'Plans & Pricing',
    question: 'Which learning plan is right for my family?',
    icon: CreditCard,
  },
  {
    title: 'Refunds & Cancellation',
    question: 'Am I eligible for a refund?',
    icon: RotateCcw,
  },
  {
    title: 'Mentorship',
    question: 'Can my child get a mentor?',
    icon: Users,
  },
  {
    title: 'Device Support',
    question: 'Can I watch lessons offline?',
    icon: Smartphone,
  },
];

export default function WelcomeScreen({ onAsk }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: 'easeOut' }}
      className="mx-auto flex w-full max-w-[700px] flex-1 flex-col items-center justify-center px-4 py-8 sm:py-12"
    >
      <BrandLogo size="lg" />

      <h2 className="mt-5 text-center text-[24px] sm:text-[30px] font-semibold tracking-tight text-ink">
        How can I help you today?
      </h2>
      <p className="mt-2 max-w-[420px] text-center text-[14px] sm:text-[15px] leading-relaxed text-muted">
        Ask me about learning plans, refunds, mentorship
        and device support.
      </p>

      <div className="mt-8 grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
        {SUGGESTIONS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.title}
              type="button"
              onClick={() => onAsk(item.question)}
              className="group flex flex-col items-start gap-2.5 rounded-[16px] border border-line bg-surface p-4 text-left shadow-card hover:border-primary/40 hover:bg-primary-light focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 transition-all"
            >
              <div className="flex h-9 w-9 items-center justify-center rounded-[11px] bg-primary-light text-primary group-hover:bg-primary-selected transition-colors">
                <Icon className="h-[18px] w-[18px]" strokeWidth={1.8} />
              </div>
              <div>
                <p className="text-[14px] font-semibold text-ink">
                  {item.title}
                </p>
                <p className="mt-0.5 text-[13px] leading-snug text-muted">
                  &ldquo;{item.question}&rdquo;
                </p>
              </div>
            </button>
          );
        })}
      </div>
    </motion.div>
  );
}
