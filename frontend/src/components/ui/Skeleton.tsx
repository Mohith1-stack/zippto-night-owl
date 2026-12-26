export function SkeletonBlock({ className = 'h-4 w-full' }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-[#172238] ${className}`} />;
}

export function PageSkeleton({ cards = 4 }: { cards?: number }) {
  return (
    <div className="space-y-6" aria-label="Loading analytics content">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: cards }).map((_, idx) => (
          <div
            key={idx}
            className="rounded-xl border border-[#243149] bg-[#111A2B] p-4 space-y-3"
          >
            <SkeletonBlock className="h-3 w-24" />
            <SkeletonBlock className="h-7 w-32" />
            <SkeletonBlock className="h-3 w-40" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-[#243149] bg-[#111A2B] p-5 space-y-4">
          <SkeletonBlock className="h-4 w-44" />
          <SkeletonBlock className="h-64 w-full" />
        </div>
        <div className="rounded-xl border border-[#243149] bg-[#111A2B] p-5 space-y-4">
          <SkeletonBlock className="h-4 w-44" />
          <SkeletonBlock className="h-64 w-full" />
        </div>
      </div>
    </div>
  );
}
