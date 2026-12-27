import type { ReactNode } from 'react';

export interface KpiCardProps {
  label: string;
  value: string;
  period?: string;
  description?: string;
  comparison?: string;
  tone?: 'neutral' | 'positive' | 'negative' | 'warning' | 'accent';
  icon?: ReactNode;
}

const VALUE_TONE: Record<NonNullable<KpiCardProps['tone']>, string> = {
  neutral: 'text-[#202124]',
  positive: 'text-[#16835D]',
  negative: 'text-[#B83225]',
  warning: 'text-[#C78727]',
  accent: 'text-[#E34234]',
};

export function KpiCard({
  label,
  value,
  period,
  description,
  comparison,
  tone = 'neutral',
  icon,
}: KpiCardProps) {
  return (
    <div className="flex flex-col justify-between rounded-lg border border-[#E7E2DC] bg-white p-4 shadow-[0_1px_2px_rgba(32,33,36,0.04)] transition-colors duration-150 hover:border-[#D5CFC7]">
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-medium tracking-wide text-[#687078] uppercase">{label}</span>
        {icon && <span className="text-[#93999E]">{icon}</span>}
      </div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight tabular-nums ${VALUE_TONE[tone]}`}>
        {value}
      </div>
      <div className="mt-2 space-y-1">
        {comparison && (
          <div className="text-xs font-medium text-[#202124] tabular-nums">{comparison}</div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-[#687078]">
          {description && <span>{description}</span>}
          {period && (
            <span className="rounded bg-[#F1EEE9] px-1.5 py-0.5 text-[10px] font-medium text-[#687078]">
              {period}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
