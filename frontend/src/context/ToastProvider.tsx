import { useCallback, useState, type ReactNode } from 'react';
import { CheckCircle2, AlertTriangle, Info, XCircle, X } from 'lucide-react';
import { MOTION_VARIANTS } from '../animations/variants';
import { ToastContext, type ToastTone } from './toastStore';

interface ToastItem {
  id: number;
  message: string;
  tone: ToastTone;
}

const TONE_STYLES: Record<ToastTone, string> = {
  info: 'border-[#E34234]/30 bg-white text-[#202124]',
  success: 'border-[#16835D]/35 bg-[#ECFDF5] text-[#16835D]',
  warning: 'border-[#C78727]/35 bg-[#FEF8EE] text-[#9A6311]',
  error: 'border-[#B83225]/35 bg-[#FCEAE7] text-[#922B21]',
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback((message: string, tone: ToastTone = 'info') => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3200);
  }, []);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-5 bottom-5 z-50 flex flex-col gap-2"
      >
        {toasts.map((t) => {
          const Icon =
            t.tone === 'success'
              ? CheckCircle2
              : t.tone === 'warning'
                ? AlertTriangle
                : t.tone === 'error'
                  ? XCircle
                  : Info;
          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-center gap-2.5 rounded-md border px-3.5 py-2.5 text-sm shadow-md ${MOTION_VARIANTS.toastEntrance} ${TONE_STYLES[t.tone]}`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="text-[#202124]">{t.message}</span>
              <button
                type="button"
                onClick={() => dismiss(t.id)}
                className="ml-1 rounded p-0.5 text-[#687078] hover:bg-[#F1EEE9] hover:text-[#202124]"
                aria-label="Dismiss notification"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
