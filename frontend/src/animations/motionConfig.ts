/**
 * Centralized timing, easing, and accessibility configuration for the
 * Zippto Night Owl motion design system.
 */

export const MOTION_DURATION_MS = {
  micro: 150,
  button: 180,
  cardHover: 200,
  dropdown: 200,
  modal: 250,
  chatMessage: 250,
  pageTransition: 300,
  sidebar: 300,
  scrollReveal: 450,
  chart: 650,
  kpiCountUp: 800,
  opening: 750,
} as const;

export const MOTION_EASING = {
  standard: 'cubic-bezier(0.16, 1, 0.3, 1)',
  easeOut: 'cubic-bezier(0.25, 1, 0.5, 1)',
  inOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
} as const;

export const STAGGER_CONFIG = {
  navStepMs: 32,
  navMaxMs: 260,
  kpiStepMs: 65,
  kpiMaxMs: 390,
  sectionStepMs: 70,
  sectionMaxMs: 280,
  heatmapStepMs: 14,
  heatmapMaxMs: 240,
} as const;

export const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';
export const MOBILE_VIEWPORT_QUERY = '(max-width: 767px)';

export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

export function isCompactViewport(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia(MOBILE_VIEWPORT_QUERY).matches;
}

export function getAdaptiveDuration(durationMs: number): number {
  if (prefersReducedMotion()) return 0;
  return isCompactViewport() ? Math.round(durationMs * 0.8) : durationMs;
}
