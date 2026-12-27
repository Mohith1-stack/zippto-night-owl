import { useEffect, useRef, useState } from 'react';
import {
  MOTION_DURATION_MS,
  REDUCED_MOTION_QUERY,
  STAGGER_CONFIG,
  getAdaptiveDuration,
  prefersReducedMotion,
} from './motionConfig';

export interface ParsedMetricDisplay {
  numeric: number;
  prefix: string;
  suffix: string;
  decimals: number;
  usesIndianGrouping: boolean;
  explicitPlus: boolean;
}

const inrCache = new Map<number, Intl.NumberFormat>();

function getIndianNumberFormatter(decimals: number): Intl.NumberFormat {
  const existing = inrCache.get(decimals);
  if (existing) return existing;
  const created = new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  inrCache.set(decimals, created);
  return created;
}

/**
 * Parses formatted KPI strings (e.g., "1,73,726", "₹9.51 Cr", "-₹21.52", "+14.86%", "85.72%")
 * so count-up animation preserves exact signs, Indian grouping, units, and final API precision.
 */
export function parseMetricDisplay(raw: string): ParsedMetricDisplay | null {
  const trimmed = raw.trim();
  const match = /^([+-]?₹?\s?)([\d,]+(?:\.\d+)?)(.*)$/.exec(trimmed);
  if (!match) return null;

  const [, rawPrefix, numPart, suffix] = match;
  // Avoid animating multi-number values or dates like "3.65% WAPE" only if trailing words stay suffix cleanly
  const cleanNum = numPart.replace(/,/g, '');
  const numericAbs = Number(cleanNum);
  if (!Number.isFinite(numericAbs)) return null;

  const isNegative = rawPrefix.startsWith('-');
  const explicitPlus = rawPrefix.startsWith('+');
  const dotIdx = cleanNum.indexOf('.');
  const decimals = dotIdx >= 0 ? cleanNum.length - dotIdx - 1 : 0;

  return {
    numeric: isNegative ? -numericAbs : numericAbs,
    prefix: rawPrefix,
    suffix,
    decimals,
    usesIndianGrouping: numPart.includes(','),
    explicitPlus,
  };
}

export function formatParsedMetric(parsed: ParsedMetricDisplay, currentValue: number): string {
  // Keep sign faithful throughout interpolation so negative values stay visibly negative
  const targetNeg = parsed.numeric < 0;
  const absVal = Math.abs(targetNeg ? Math.min(0, currentValue) : Math.max(0, currentValue));

  const formattedNum = parsed.usesIndianGrouping
    ? getIndianNumberFormatter(parsed.decimals).format(absVal)
    : absVal.toFixed(parsed.decimals);

  return `${parsed.prefix}${formattedNum}${parsed.suffix}`;
}

function easeOutCubic(t: number): number {
  return 1 - Math.pow(1 - t, 3);
}

/**
 * React hook subscribing to prefers-reduced-motion changes.
 */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() => prefersReducedMotion());

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia(REDUCED_MOTION_QUERY);
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  return reduced;
}

const visitedRoutes = new Set<string>();

export function wasRouteVisited(pathname: string): boolean {
  return visitedRoutes.has(pathname);
}

export function markRouteVisited(pathname: string): void {
  visitedRoutes.add(pathname);
}

/**
 * Counts up KPI values on initial display (~800ms) when animateFromZero is true,
 * and smoothly tweens between values on filter updates without resetting back to 0.
 * Always resolves strictly to the exact target string on completion.
 */
export function useCountUp(
  targetValue: string,
  durationMs: number = MOTION_DURATION_MS.kpiCountUp,
  animateFromZero: boolean = true,
): string {
  const reduced = useReducedMotion();
  const parsed = parseMetricDisplay(targetValue);
  const [display, setDisplay] = useState<string>(targetValue);
  const prevNumericRef = useRef<number | null>(null);
  const hasMountedRef = useRef<boolean>(false);

  useEffect(() => {
    if (!parsed || reduced) {
      prevNumericRef.current = parsed?.numeric ?? null;
      hasMountedRef.current = true;
      return;
    }

    const fromValue = hasMountedRef.current && prevNumericRef.current !== null
      ? prevNumericRef.current
      : animateFromZero
        ? 0
        : parsed.numeric;
    const toValue = parsed.numeric;
    const isInitial = !hasMountedRef.current;
    hasMountedRef.current = true;
    prevNumericRef.current = toValue;

    if (fromValue === toValue) {
      const raf = window.requestAnimationFrame(() => setDisplay(targetValue));
      return () => window.cancelAnimationFrame(raf);
    }

    const totalDuration = getAdaptiveDuration(isInitial ? durationMs : 420);
    if (totalDuration <= 0) {
      const raf = window.requestAnimationFrame(() => setDisplay(targetValue));
      return () => window.cancelAnimationFrame(raf);
    }

    let rafId = 0;
    const startTs = performance.now();

    const step = (now: number) => {
      const elapsed = now - startTs;
      const progress = Math.min(1, elapsed / totalDuration);
      if (progress >= 1) {
        setDisplay(targetValue);
        return;
      }
      const eased = easeOutCubic(progress);
      const val = fromValue + (toValue - fromValue) * eased;
      setDisplay(formatParsedMetric(parsed, val));
      rafId = window.requestAnimationFrame(step);
    };

    rafId = window.requestAnimationFrame(step);
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [targetValue, durationMs, animateFromZero, reduced, parsed]);

  return reduced || !parsed ? targetValue : display;
}

export function clampStaggerDelay(
  index: number,
  stepMs: number = STAGGER_CONFIG.kpiStepMs,
  maxMs: number = STAGGER_CONFIG.kpiMaxMs,
): number {
  if (prefersReducedMotion() || index <= 0) return 0;
  return Math.min(index * stepMs, maxMs);
}

/**
 * Unified Recharts animation props respecting prefers-reduced-motion.
 */
export function getChartAnimationProps(options?: {
  duration?: number;
  begin?: number;
  enabled?: boolean;
}) {
  const {
    duration = MOTION_DURATION_MS.chart,
    begin = 0,
    enabled = true,
  } = options ?? {};

  const active = enabled && !prefersReducedMotion();
  return {
    isAnimationActive: active,
    animationDuration: active ? getAdaptiveDuration(duration) : 0,
    animationBegin: active ? begin : 0,
    animationEasing: 'ease-out' as const,
  };
}
