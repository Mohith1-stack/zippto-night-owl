import { useEffect, useRef, useState } from 'react';
import { prefersReducedMotion } from './motionConfig';

export interface ScrollRevealOptions {
  /** Minimum fraction visible before triggering reveal (default: 0.08). */
  threshold?: number;
  /** Viewport root margin (default: '0px 0px -24px 0px'). */
  rootMargin?: string;
  /** Reveal only once and unobserve immediately (default: true). */
  once?: boolean;
  /** Force immediate visibility without waiting for IntersectionObserver. */
  immediate?: boolean;
}

/**
 * Observes section visibility with IntersectionObserver so below-the-fold sections
 * reveal smoothly once without repeatedly hiding/showing on scroll.
 */
export function useScrollReveal<T extends HTMLElement = HTMLDivElement>(
  options: ScrollRevealOptions = {},
) {
  const {
    threshold = 0.06,
    rootMargin = '0px 0px -20px 0px',
    once = true,
    immediate = false,
  } = options;

  const ref = useRef<T | null>(null);
  const [visible, setVisible] = useState<boolean>(() => {
    if (immediate || prefersReducedMotion()) return true;
    if (typeof window === 'undefined' || typeof IntersectionObserver === 'undefined') {
      return true;
    }
    return false;
  });

  useEffect(() => {
    if (visible) return;
    const node = ref.current;
    if (!node) return;

    // Above-the-fold check so initial viewport sections reveal cleanly right away
    const rect = node.getBoundingClientRect();
    if (rect.top <= window.innerHeight * 0.96 || prefersReducedMotion()) {
      const raf = window.requestAnimationFrame(() => setVisible(true));
      return () => window.cancelAnimationFrame(raf);
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting || entry.boundingClientRect.top <= window.innerHeight) {
            setVisible(true);
            if (once) {
              observer.unobserve(entry.target);
            }
          }
        }
      },
      { threshold, rootMargin },
    );

    observer.observe(node);

    // Safety guarantee so slow headless renders or unusual scroll heights never leave content hidden
    const fallbackTimer = window.setTimeout(() => {
      setVisible(true);
    }, 1800);

    return () => {
      observer.disconnect();
      window.clearTimeout(fallbackTimer);
    };
  }, [visible, threshold, rootMargin, once]);

  return { ref, visible };
}
