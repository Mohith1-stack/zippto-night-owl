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
      className="flex flex-col items-center justify-center rounded-lg border border-[#B83225]/30 bg-white p-8 text-center"
    >
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[#FCEAE7] text-[#B83225]">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-[#202124]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#687078]">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-md border border-[#E7E2DC] bg-white px-3 py-1.5 text-xs font-medium text-[#202124] transition-colors hover:border-[#E34234] hover:text-[#E34234]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry query
        </button>
      )}
    </div>
  );
}
