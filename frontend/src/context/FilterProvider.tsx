import { useCallback, useMemo, useState, type ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { CanonicalCity, ExperimentGroup, GlobalFilters, PeriodPreset } from '../types/analytics';
import { DEFAULT_FILTERS, FilterContext, FULL_START_DATE, LAUNCH_START_DATE } from './filterStore';

const VALID_CITIES = new Set<string>(['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']);
const VALID_GROUPS = new Set<string>(['control', 'free_delivery']);

function parseInitialFilters(params: URLSearchParams): GlobalFilters {
  const periodParam = params.get('period');
  const period: PeriodPreset =
    periodParam === 'all_16_weeks' || periodParam === 'custom' || periodParam === 'since_launch'
      ? periodParam
      : 'since_launch';

  const cityParam = params.get('city') ?? '';
  const city = (VALID_CITIES.has(cityParam) ? cityParam : '') as CanonicalCity | '';

  const groupParam = params.get('experiment_group') ?? '';
  const experimentGroup = (VALID_GROUPS.has(groupParam) ? groupParam : '') as ExperimentGroup | '';

  const weekParam = params.get('week') ?? '';
  const weekNum = Number(weekParam);
  const week = weekParam && Number.isInteger(weekNum) && weekNum >= 1 && weekNum <= 16 ? String(weekNum) : '';

  const startDate =
    params.get('start_date') ?? (period === 'all_16_weeks' ? FULL_START_DATE : LAUNCH_START_DATE);
  const endDate = params.get('end_date') ?? '';
  const hourBand = params.get('hour_band') ?? '';

  return {
    period,
    city,
    startDate,
    endDate,
    week,
    hourBand,
    experimentGroup,
  };
}

function serializeFilters(next: GlobalFilters): URLSearchParams {
  const sp = new URLSearchParams();
  if (next.period !== 'since_launch') sp.set('period', next.period);
  if (next.city) sp.set('city', next.city);
  if (next.startDate && !(next.period === 'since_launch' && next.startDate === LAUNCH_START_DATE)) {
    sp.set('start_date', next.startDate);
  }
  if (next.endDate) sp.set('end_date', next.endDate);
  if (next.week) sp.set('week', next.week);
  if (next.hourBand) sp.set('hour_band', next.hourBand);
  if (next.experimentGroup) sp.set('experiment_group', next.experimentGroup);
  return sp;
}

export function FilterProvider({ children }: { children: ReactNode }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState<GlobalFilters>(() => parseInitialFilters(searchParams));

  const dateError = useMemo(() => {
    if (filters.startDate && filters.endDate && filters.startDate > filters.endDate) {
      return 'Start date cannot be later than end date.';
    }
    return null;
  }, [filters.startDate, filters.endDate]);

  const applyFilters = useCallback(
    (updater: (prev: GlobalFilters) => GlobalFilters) => {
      setFilters((prev) => {
        const next = updater(prev);
        setSearchParams(serializeFilters(next), { replace: true });
        return next;
      });
    },
    [setSearchParams],
  );

  const setPeriod = useCallback(
    (period: PeriodPreset) => {
      applyFilters((prev) => {
        if (period === 'since_launch') {
          return { ...prev, period, startDate: LAUNCH_START_DATE, endDate: '', week: '' };
        }
        if (period === 'all_16_weeks') {
          return { ...prev, period, startDate: FULL_START_DATE, endDate: '', week: '' };
        }
        return { ...prev, period, week: '' };
      });
    },
    [applyFilters],
  );

  const updateFilter = useCallback(
    <K extends keyof GlobalFilters>(key: K, value: GlobalFilters[K]) => {
      applyFilters((prev) => {
        const next: GlobalFilters = { ...prev, [key]: value };
        if (key === 'startDate' || key === 'endDate') {
          next.period = 'custom';
          next.week = '';
        }
        if (key === 'week' && value) {
          next.period = Number(value) >= 9 ? 'since_launch' : 'all_16_weeks';
        }
        return next;
      });
    },
    [applyFilters],
  );

  const resetFilters = useCallback(() => {
    setFilters(DEFAULT_FILTERS);
    setSearchParams(new URLSearchParams(), { replace: true });
  }, [setSearchParams]);

  const periodSummaryLabel = useMemo(() => {
    if (filters.week) {
      const w = Number(filters.week);
      return w >= 9
        ? `Week ${w} (Post-Launch Wk ${w - 8})`
        : `Week ${w} (Pre-Launch)`;
    }
    if (filters.period === 'all_16_weeks') {
      return 'All 16 Weeks (2026-08-03 onward)';
    }
    if (filters.period === 'since_launch' && !filters.endDate) {
      return 'Since Launch (2026-09-28 onward · 8 Weeks)';
    }
    return `${filters.startDate || 'Start'} to ${filters.endDate || 'End'}`;
  }, [filters.period, filters.startDate, filters.endDate, filters.week]);

  const value = useMemo(
    () => ({
      filters,
      dateError,
      setPeriod,
      updateFilter,
      resetFilters,
      periodSummaryLabel,
    }),
    [filters, dateError, setPeriod, updateFilter, resetFilters, periodSummaryLabel],
  );

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}
