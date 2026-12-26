import { useCallback, useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  Database,
  Menu,
  Moon,
  RotateCcw,
  X,
  Calendar,
} from 'lucide-react';
import { HOUR_BAND_OPTIONS, NAV_ITEMS } from '../config/navigation';
import { useFilters } from '../context/filterStore';
import { useToast } from '../context/toastStore';
import { useApiQuery } from '../hooks/useApiQuery';
import { fetchHealth } from '../services/api';
import type { CanonicalCity, ExperimentGroup } from '../types/analytics';

const CITIES: CanonicalCity[] = ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'];

export function AppLayout({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const {
    filters,
    dateError,
    setPeriod,
    updateFilter,
    resetFilters,
    periodSummaryLabel,
  } = useFilters();
  const { pushToast } = useToast();

  const healthFetcher = useCallback((signal: AbortSignal) => fetchHealth(signal), []);
  const { data: health } = useApiQuery(healthFetcher);

  const activeNav = NAV_ITEMS.find((item) => item.path === location.pathname) ?? NAV_ITEMS[0];

  const handleReset = () => {
    resetFilters();
    pushToast('Filters reset to Since Launch (2026-09-28 onward)', 'info');
  };

  const dbConnected = health?.database === 'connected';
  const usingFallback = health?.analytics_source === 'local_sqlite_test_db';

  const dbBadge = !health ? (
    <span className="inline-flex items-center gap-1.5 rounded-md border border-[#243149] bg-[#172238] px-2.5 py-1 text-[11px] text-slate-400">
      <span className="h-1.5 w-1.5 rounded-full bg-slate-500" />
      Checking DB...
    </span>
  ) : dbConnected ? (
    <span
      title={health.database_detail}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#22C55E]/35 bg-[#22C55E]/10 px-2.5 py-1 text-[11px] font-medium text-[#22C55E]"
    >
      <Database className="h-3 w-3" />
      PostgreSQL Connected
    </span>
  ) : (
    <span
      title={`PostgreSQL disconnected (${health.database_detail}). Serving verified warehouse via ${health.analytics_source}.`}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#FBBF24]/35 bg-[#FBBF24]/10 px-2.5 py-1 text-[11px] font-medium text-[#FBBF24]"
    >
      <Database className="h-3 w-3" />
      PG Disconnected · {usingFallback ? 'Local Warehouse DB' : 'Unavailable'}
    </span>
  );

  const hasActiveOverride =
    filters.period !== 'since_launch' ||
    Boolean(filters.city) ||
    Boolean(filters.endDate) ||
    Boolean(filters.week) ||
    Boolean(filters.hourBand) ||
    Boolean(filters.experimentGroup);

  return (
    <div className="min-h-screen bg-[#080D19] text-slate-100 flex">
      {/* Mobile Sidebar Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-[#243149] bg-[#0B1220] transition-all duration-200 lg:static ${
          collapsed ? 'lg:w-[74px]' : 'lg:w-64'
        } ${mobileOpen ? 'translate-x-0 w-64' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#243149] px-4">
          <div className={`flex items-center gap-2.5 overflow-hidden ${collapsed ? 'lg:justify-center lg:w-full' : ''}`}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-[#8B7CFF]">
              <Moon className="h-4 w-4" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="truncate text-xs font-bold tracking-wider text-slate-100 uppercase">
                  ZIPPTO NIGHT OWL
                </div>
                <div className="truncate text-[10px] text-slate-400">
                  Late Night Delivery Intelligence
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded p-1 text-slate-400 hover:bg-[#172238] hover:text-slate-100 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-4" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={`${item.path}${location.search}`}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-medium transition-colors ${
                    isActive
                      ? 'border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-white'
                      : 'border border-transparent text-slate-400 hover:bg-[#172238] hover:text-slate-100'
                  } ${collapsed ? 'lg:justify-center lg:px-2' : ''}`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[#243149] p-3">
          {!collapsed && (
            <div className="mb-3 rounded-lg border border-[#243149] bg-[#111A2B] p-2.5 text-[11px] text-slate-400">
              <div className="font-medium text-slate-200">Night Window (IST)</div>
              <div className="mt-0.5">00:00–03:59 Asia/Kolkata</div>
              <div className="mt-0.5 text-[10px] text-slate-500">Launch: 2026-09-28</div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden w-full items-center justify-center gap-2 rounded-lg border border-[#243149] bg-[#111A2B] px-2.5 py-2 text-xs text-slate-300 hover:border-[#8B7CFF]/50 hover:text-white lg:flex"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <>
                <ChevronLeft className="h-4 w-4" />
                <span>Collapse Sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-30 border-b border-[#243149] bg-[#0B1220]/95 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-lg border border-[#243149] bg-[#172238] p-2 text-slate-300 hover:text-white lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <h1 className="text-base font-semibold tracking-tight text-slate-100 sm:text-lg">
                  {activeNav.label}
                </h1>
                <p className="text-xs text-slate-400">{activeNav.subtitle}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {dbBadge}
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[#243149] bg-[#172238] px-2.5 py-1 text-[11px] text-slate-300">
                <Calendar className="h-3 w-3 text-[#8B7CFF]" />
                {periodSummaryLabel}
              </span>
            </div>
          </div>

          {/* Global Filter Bar */}
          <div className="flex flex-wrap items-center gap-2 border-t border-[#243149]/80 bg-[#080D19]/80 px-4 py-2.5 sm:px-6">
            {/* Period Preset */}
            <div className="inline-flex rounded-lg border border-[#243149] bg-[#111A2B] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setPeriod('since_launch')}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  filters.period === 'since_launch' && !filters.week
                    ? 'bg-[#8B7CFF] text-white'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                Since Launch (8 Wks)
              </button>
              <button
                type="button"
                onClick={() => setPeriod('all_16_weeks')}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  filters.period === 'all_16_weeks' && !filters.week
                    ? 'bg-[#8B7CFF] text-white'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                All 16 Weeks
              </button>
            </div>

            {/* City */}
            <select
              aria-label="Filter by city"
              value={filters.city}
              onChange={(e) => updateFilter('city', e.target.value as CanonicalCity | '')}
              className="rounded-lg border border-[#243149] bg-[#111A2B] px-2.5 py-1.5 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="">All Cities (4)</option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>

            {/* Week */}
            <select
              aria-label="Filter by week"
              value={filters.week}
              onChange={(e) => updateFilter('week', e.target.value)}
              className="rounded-lg border border-[#243149] bg-[#111A2B] px-2.5 py-1.5 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="">All Weeks in Period</option>
              {Array.from({ length: 16 }, (_, idx) => idx + 1).map((w) => (
                <option key={w} value={String(w)}>
                  Week {w} {w >= 9 ? `(Launch Wk ${w - 8})` : '(Pre-launch)'}
                </option>
              ))}
            </select>

            {/* Hour Band */}
            <select
              aria-label="Filter by hour band"
              value={filters.hourBand}
              onChange={(e) => updateFilter('hourBand', e.target.value)}
              className="rounded-lg border border-[#243149] bg-[#111A2B] px-2.5 py-1.5 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="">All Hour Bands</option>
              {HOUR_BAND_OPTIONS.map((hb) => (
                <option key={hb} value={hb}>
                  {hb}
                </option>
              ))}
            </select>

            {/* Experiment Group */}
            <select
              aria-label="Filter by experiment group"
              value={filters.experimentGroup}
              onChange={(e) =>
                updateFilter('experimentGroup', e.target.value as ExperimentGroup | '')
              }
              className="rounded-lg border border-[#243149] bg-[#111A2B] px-2.5 py-1.5 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
            >
              <option value="">All Exp Groups</option>
              <option value="free_delivery">free_delivery</option>
              <option value="control">control</option>
            </select>

            {/* Custom Date Range */}
            <div className="flex items-center gap-1.5 text-xs">
              <input
                type="date"
                aria-label="Start date"
                value={filters.startDate}
                onChange={(e) => updateFilter('startDate', e.target.value)}
                className="rounded-lg border border-[#243149] bg-[#111A2B] px-2 py-1 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
              />
              <span className="text-slate-500">to</span>
              <input
                type="date"
                aria-label="End date"
                value={filters.endDate}
                onChange={(e) => updateFilter('endDate', e.target.value)}
                className="rounded-lg border border-[#243149] bg-[#111A2B] px-2 py-1 text-xs text-slate-200 focus:border-[#8B7CFF] focus:outline-none"
              />
            </div>

            {hasActiveOverride && (
              <button
                type="button"
                onClick={handleReset}
                className="inline-flex items-center gap-1 rounded-lg border border-[#243149] bg-[#172238] px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:border-[#8B7CFF] hover:text-white"
              >
                <RotateCcw className="h-3 w-3" />
                Reset
              </button>
            )}

            {dateError && (
              <span className="text-xs font-medium text-[#F87171]">{dateError}</span>
            )}
          </div>
        </header>

        {/* Page Container */}
        <main className="mx-auto w-full max-w-[1600px] flex-1 p-4 sm:p-6">
          {dateError ? (
            <div className="rounded-xl border border-[#F87171]/40 bg-[#111A2B] p-6 text-sm text-[#F87171]">
              Invalid date selection: {dateError} Adjust Start Date or End Date or click Reset.
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}
