import { AlertTriangle, RefreshCw } from 'lucide-react';

export function ErrorState({
  title = 'Unable to load analytics data',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-xl border border-[#F87171]/35 bg-[#111A2B] p-8 text-center"
    >
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#F87171]/15 text-[#F87171]">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-slate-100">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-400">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-[#243149] bg-[#172238] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-[#8B7CFF] hover:text-white"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry query
        </button>
      )}
    </div>
  );
}
