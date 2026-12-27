export function ThinkingDots({ label = 'Querying warehouse metrics' }: { label?: string }) {
  return (
    <div className="inline-flex items-center gap-2.5 text-xs text-[#687078]">
      <span className="inline-flex items-center gap-1" aria-hidden="true">
        <span className="zippto-thinking-dot h-1.5 w-1.5 rounded-full bg-[#E34234]" style={{ animationDelay: '0ms' }} />
        <span className="zippto-thinking-dot h-1.5 w-1.5 rounded-full bg-[#E34234]" style={{ animationDelay: '160ms' }} />
        <span className="zippto-thinking-dot h-1.5 w-1.5 rounded-full bg-[#E34234]" style={{ animationDelay: '320ms' }} />
      </span>
      <span>{label}...</span>
    </div>
  );
}
