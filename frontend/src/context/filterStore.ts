import { createContext, useContext } from 'react';
import type { GlobalFilters, PeriodPreset } from '../types/analytics';

export const LAUNCH_START_DATE = '2026-09-28';
export const FULL_START_DATE = '2026-08-03';
export const FULL_END_DATE = '';

export const DEFAULT_FILTERS: GlobalFilters = {
  period: 'since_launch',
  city: '',
  startDate: LAUNCH_START_DATE,
  endDate: '',
  week: '',
  hourBand: '',
  experimentGroup: '',
};

export interface FilterContextValue {
  filters: GlobalFilters;
  dateError: string | null;
  setPeriod: (period: PeriodPreset) => void;
  updateFilter: <K extends keyof GlobalFilters>(key: K, value: GlobalFilters[K]) => void;
  resetFilters: () => void;
  periodSummaryLabel: string;
}

export const FilterContext = createContext<FilterContextValue | null>(null);

export function useFilters(): FilterContextValue {
  const ctx = useContext(FilterContext);
  if (!ctx) {
    throw new Error('useFilters must be used inside FilterProvider');
  }
  return ctx;
}
