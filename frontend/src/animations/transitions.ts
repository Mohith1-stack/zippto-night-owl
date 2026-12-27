import type { CSSProperties } from 'react';
import { MOTION_EASING, STAGGER_CONFIG, prefersReducedMotion } from './motionConfig';

/**
 * Reusable CSS/Tailwind interaction classes and transition helpers.
 */

export const CARD_HOVER_CLASS =
  'transition-[transform,box-shadow,border-color] duration-200 ease-[cubic-bezier(0.16,1,0.3,1)] hover:-translate-y-0.5 hover:border-[#E34234]/45 hover:shadow-[0_6px_16px_rgba(32,33,36,0.06)]';

export const PRIMARY_BUTTON_CLASS =
  'transition-[background-color,transform,box-shadow] duration-[180ms] ease-out hover:-translate-y-[1px] hover:shadow-[0_2px_8px_rgba(227,66,52,0.22)] active:translate-y-0 active:scale-[0.985]';

export const SECONDARY_BUTTON_CLASS =
  'transition-[background-color,border-color,color,transform] duration-[180ms] ease-out hover:border-[#E34234] hover:bg-[#FFF4F1]/60 hover:text-[#202124] active:scale-[0.985]';

export const FILTER_CONTROL_CLASS =
  'transition-[border-color,box-shadow,background-color] duration-200 ease-out hover:border-[#D5CFC7] focus:border-[#E34234] focus:shadow-[0_0_0_3px_rgba(227,66,52,0.12)] focus:outline-none';

export const TABLE_ROW_HOVER_CLASS =
  'transition-colors duration-150 ease-out';

export const SIDEBAR_CONTAINER_CLASS =
  'transition-[width,transform] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)]';

export function buildStaggerStyle(
  index: number,
  stepMs: number = STAGGER_CONFIG.kpiStepMs,
  maxMs: number = STAGGER_CONFIG.kpiMaxMs,
): CSSProperties | undefined {
  if (prefersReducedMotion() || index <= 0) {
    return undefined;
  }
  const delay = Math.min(index * stepMs, maxMs);
  return {
    animationDelay: `${delay}ms`,
    transitionDelay: `${delay}ms`,
  };
}

export function buildRevealTransitionStyle(
  visible: boolean,
  durationMs: number = 450,
  delayMs: number = 0,
): CSSProperties {
  if (prefersReducedMotion()) {
    return {
      opacity: 1,
      transform: 'none',
    };
  }
  return {
    opacity: visible ? 1 : 0,
    transform: visible ? 'translate3d(0, 0, 0)' : 'translate3d(0, 14px, 0)',
    transitionProperty: 'opacity, transform',
    transitionDuration: `${durationMs}ms`,
    transitionTimingFunction: MOTION_EASING.standard,
    transitionDelay: `${delayMs}ms`,
  };
}
