import type { ReactNode } from 'react';

type BadgeTone = 'neutral' | 'accent' | 'positive' | 'negative' | 'warning' | 'info' | 'success' | 'danger';

const BADGE_CLASSES: Record<BadgeTone, string> = {
  neutral: 'border-[#E7E2DC] bg-[#F1EEE9] text-[#687078]',
  accent: 'border-[#E34234]/25 bg-[#FCEAE7] text-[#922B21]',
  info: 'border-[#4775A8]/25 bg-[#EFF5FB] text-[#325985]',
  positive: 'border-[#16835D]/25 bg-[#ECFDF5] text-[#16835D]',
  success: 'border-[#16835D]/25 bg-[#ECFDF5] text-[#16835D]',
  negative: 'border-[#B83225]/25 bg-[#FCEAE7] text-[#922B21]',
  danger: 'border-[#B83225]/25 bg-[#FCEAE7] text-[#922B21]',
  warning: 'border-[#C78727]/30 bg-[#FEF8EE] text-[#9A6311]',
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
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-[11px] font-medium ${BADGE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
