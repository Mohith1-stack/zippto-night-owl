import { useEffect, type ReactNode } from 'react';
import { markRouteVisited } from '../../animations/animationUtils';
import { MOTION_VARIANTS } from '../../animations/variants';

/**
 * Applies a subtle 280ms route entrance transition without blanking the viewport
 * and marks routes as visited once their initial opening finishes.
 */
export function PageTransition({
  routeKey,
  children,
}: {
  routeKey: string;
  children: ReactNode;
}) {
  useEffect(() => {
    const timer = window.setTimeout(() => {
      markRouteVisited(routeKey);
    }, 1100);
    return () => window.clearTimeout(timer);
  }, [routeKey]);

  return (
    <div key={routeKey} className={MOTION_VARIANTS.pageTransition}>
      {children}
    </div>
  );
}
