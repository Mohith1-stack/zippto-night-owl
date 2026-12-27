import type { ReactNode } from 'react';

interface CardProps {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  elevated?: boolean;
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className = '',
  elevated = false,
}: CardProps) {
  return (
    <section
      className={`rounded-lg border border-[#E7E2DC] ${
        elevated ? 'bg-[#FFF4F1]' : 'bg-white shadow-[0_1px_2px_rgba(32,33,36,0.04)]'
      } p-5 transition-[box-shadow,border-color] duration-200 ease-out hover:border-[#D5CFC7] hover:shadow-[0_4px_12px_rgba(32,33,36,0.04)] ${className}`}
    >
      {(title || subtitle || action) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && (
              <h2 className="text-sm font-semibold tracking-tight text-[#202124]">{title}</h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-[#687078]">{subtitle}</p>}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function CardHeader({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`mb-3 flex items-center justify-between gap-2 ${className}`}>{children}</div>;
}

export function CardContent({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={className}>{children}</div>;
}
