import type { ReactNode } from 'react';

type BadgeTone = 'neutral' | 'accent' | 'positive' | 'negative' | 'warning' | 'info' | 'success' | 'danger';

const BADGE_CLASSES: Record<BadgeTone, string> = {
  neutral: 'border-[#243149] bg-[#172238] text-slate-300',
  accent: 'border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-[#A99EFF]',
  info: 'border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-[#A99EFF]',
  positive: 'border-[#22C55E]/35 bg-[#22C55E]/15 text-[#22C55E]',
  success: 'border-[#22C55E]/35 bg-[#22C55E]/15 text-[#22C55E]',
  negative: 'border-[#F87171]/35 bg-[#F87171]/15 text-[#F87171]',
  danger: 'border-[#F87171]/35 bg-[#F87171]/15 text-[#F87171]',
  warning: 'border-[#FBBF24]/35 bg-[#FBBF24]/15 text-[#FBBF24]',
};

export function Badge({
  children,
  tone = 'neutral',
  className = '',
}: {
  children: ReactNode;
  tone?: BadgeTone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium ${BADGE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
