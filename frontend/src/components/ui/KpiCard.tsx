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
  neutral: 'text-slate-100',
  positive: 'text-[#22C55E]',
  negative: 'text-[#F87171]',
  warning: 'text-[#FBBF24]',
  accent: 'text-[#8B7CFF]',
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
    <div className="flex flex-col justify-between rounded-xl border border-[#243149] bg-[#111A2B] p-4 transition-colors hover:border-[#334666]">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium tracking-wide text-slate-400 uppercase">{label}</span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight tabular-nums ${VALUE_TONE[tone]}`}>
        {value}
      </div>
      <div className="mt-2 space-y-1">
        {comparison && (
          <div className="text-xs font-medium text-slate-300 tabular-nums">{comparison}</div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-slate-400">
          {description && <span>{description}</span>}
          {period && (
            <span className="rounded bg-[#172238] px-1.5 py-0.5 text-[10px] text-slate-300">
              {period}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
