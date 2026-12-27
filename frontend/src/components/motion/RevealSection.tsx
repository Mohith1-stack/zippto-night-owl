import type { ReactNode } from 'react';
import { MOTION_DURATION_MS, STAGGER_CONFIG } from '../../animations/motionConfig';
import { useScrollReveal } from '../../animations/scrollObserver';
import { buildRevealTransitionStyle } from '../../animations/transitions';

interface RevealSectionProps {
  children: ReactNode;
  className?: string;
  staggerIndex?: number;
  immediate?: boolean;
}

/**
 * Progressively reveals dashboard bands on scroll using IntersectionObserver,
 * moving gently upward (14px -> 0) and fading in once without hiding content on re-scroll.
 */
export function RevealSection({
  children,
  className = '',
  staggerIndex = 0,
  immediate = false,
}: RevealSectionProps) {
  const { ref, visible } = useScrollReveal<HTMLDivElement>({ immediate });
  const delay = Math.min(staggerIndex * STAGGER_CONFIG.sectionStepMs, STAGGER_CONFIG.sectionMaxMs);
  const style = buildRevealTransitionStyle(visible, MOTION_DURATION_MS.scrollReveal, delay);

  return (
    <div ref={ref} style={style} className={className}>
      {children}
    </div>
  );
}
