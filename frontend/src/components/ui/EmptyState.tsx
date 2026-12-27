import { Inbox } from 'lucide-react';
import type { ReactNode } from 'react';
import { MOTION_VARIANTS } from '../../animations/variants';

export function EmptyState({
  title = 'No matching records',
  description = 'Try clearing or widening one of the active filters.',
  action,
}: {
  title?: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className={`flex flex-col items-center justify-center rounded-lg border border-[#E7E2DC] bg-white p-8 text-center ${MOTION_VARIANTS.emptyState}`}>
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#F1EEE9] text-[#687078]">
        <Inbox className="h-5 w-5" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#202124]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#687078]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
