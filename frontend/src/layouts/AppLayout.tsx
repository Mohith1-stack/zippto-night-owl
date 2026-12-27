import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  ArrowUp,
  ChevronLeft,
  ChevronRight,
  Database,
  Menu,
  Moon,
  RotateCcw,
  X,
  Calendar,
} from 'lucide-react';
import { STAGGER_CONFIG } from '../animations/motionConfig';
import {
  FILTER_CONTROL_CLASS,
  SECONDARY_BUTTON_CLASS,
  SIDEBAR_CONTAINER_CLASS,
  buildStaggerStyle,
} from '../animations/transitions';
import { MOTION_VARIANTS } from '../animations/variants';
import { PageTransition } from '../components/motion/PageTransition';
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
  const [hasScrolled, setHasScrolled] = useState(false);
  const location = useLocation();

  useEffect(() => {
    const onScroll = () => {
      setHasScrolled(window.scrollY > 12);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);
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
    <span className="inline-flex items-center gap-1.5 rounded border border-[#E7E2DC] bg-[#F8F6F2] px-2.5 py-1 text-[11px] text-[#687078]">
      <span className="h-1.5 w-1.5 rounded-full bg-[#93999E]" />
      Checking DB...
    </span>
  ) : dbConnected ? (
    <span
      title={health.database_detail}
      className="inline-flex items-center gap-1.5 rounded border border-[#16835D]/30 bg-[#ECFDF5] px-2.5 py-1 text-[11px] font-medium text-[#16835D]"
    >
      <Database className="h-3 w-3" />
      PostgreSQL Connected
    </span>
  ) : (
    <span
      title={`PostgreSQL disconnected (${health.database_detail}). Serving verified warehouse via ${health.analytics_source}.`}
      className="inline-flex items-center gap-1.5 rounded border border-[#C78727]/35 bg-[#FEF8EE] px-2.5 py-1 text-[11px] font-medium text-[#9A6311]"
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
    <div className={`min-h-screen bg-[#F8F6F2] text-[#202124] flex ${MOTION_VARIANTS.shellOpening}`}>
      {/* Mobile Sidebar Backdrop */}
      <div
        aria-hidden={!mobileOpen}
        className={`fixed inset-0 z-40 bg-[#202124]/30 transition-opacity duration-300 lg:hidden ${
          mobileOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
        }`}
        onClick={() => setMobileOpen(false)}
      />

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-[#E7E2DC] bg-white ${SIDEBAR_CONTAINER_CLASS} lg:static ${
          collapsed ? 'lg:w-[74px]' : 'lg:w-64'
        } ${mobileOpen ? 'translate-x-0 w-64 shadow-xl' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#E7E2DC] px-4">
          <div className={`flex items-center gap-2.5 overflow-hidden transition-opacity duration-200 hover:opacity-90 ${MOTION_VARIANTS.wordmarkEntrance} ${collapsed ? 'lg:justify-center lg:w-full' : ''}`}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-[#E34234] text-white transition-colors duration-200 hover:bg-[#B83225]">
              <Moon className="h-4 w-4" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="truncate text-sm font-bold tracking-tight text-[#202124]">
                  ZIPPTO
                </div>
                <div className="truncate text-[11px] font-medium text-[#687078]">
                  Night Owl
                </div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded p-1 text-[#687078] hover:bg-[#F1EEE9] hover:text-[#202124] lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-4" aria-label="Primary navigation">
          {NAV_ITEMS.map((item, idx) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={`${item.path}${location.search}`}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                style={buildStaggerStyle(idx, STAGGER_CONFIG.navStepMs, STAGGER_CONFIG.navMaxMs)}
                className={({ isActive }) =>
                  `group relative flex items-center gap-3 rounded-md px-3 py-2 text-xs font-medium transition-[background-color,color,border-color] duration-200 ${MOTION_VARIANTS.navItemEntrance} ${
                    isActive
                      ? 'border-l-[3px] border-[#E34234] bg-[#FFF4F1] text-[#922B21] font-semibold'
                      : 'border-l-[3px] border-transparent text-[#687078] hover:bg-[#F8F6F2] hover:text-[#202124]'
                  } ${collapsed ? 'lg:justify-center lg:px-2' : ''}`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`h-4 w-4 shrink-0 transition-colors duration-150 ${
                        isActive ? 'text-[#E34234]' : 'text-[#687078] group-hover:text-[#E34234]'
                      }`}
                    />
                    {!collapsed && (
                      <span className="truncate transition-opacity duration-200">{item.label}</span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[#E7E2DC] p-3">
          {!collapsed && (
            <div className="mb-3 rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-2.5 text-[11px] text-[#687078]">
              <div className="font-medium text-[#202124]">Night Window (IST)</div>
              <div className="mt-0.5">00:00–03:59 Asia/Kolkata</div>
              <div className="mt-0.5 text-[10px] text-[#93999E]">Launch: 2026-09-28</div>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden w-full items-center justify-center gap-2 rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs text-[#687078] transition-colors hover:border-[#E34234] hover:text-[#202124] lg:flex"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <>
                <ChevronLeft className="h-4 w-4" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header
          className={`sticky top-0 z-30 border-b border-[#E7E2DC] bg-white transition-shadow duration-200 ${MOTION_VARIANTS.headerEntrance} ${
            hasScrolled ? 'shadow-[0_2px_10px_rgba(32,33,36,0.06)]' : ''
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-md border border-[#E7E2DC] bg-white p-2 text-[#687078] hover:border-[#E34234] hover:text-[#202124] lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <h1 className="text-base font-semibold tracking-tight text-[#202124] sm:text-lg">
                  {activeNav.label}
                </h1>
                <p className="text-xs text-[#687078]">{activeNav.subtitle}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {dbBadge}
              <span className="inline-flex items-center gap-1.5 rounded border border-[#E7E2DC] bg-[#F8F6F2] px-2.5 py-1 text-[11px] text-[#202124]">
                <Calendar className="h-3 w-3 text-[#E34234]" />
                {periodSummaryLabel}
              </span>
            </div>
          </div>

          {/* Global Filter Bar */}
          <div className="flex flex-wrap items-center gap-2 border-t border-[#E7E2DC] bg-[#F8F6F2] px-4 py-2 sm:px-6">
            {/* Period Preset */}
            <div className="inline-flex rounded-md border border-[#E7E2DC] bg-white p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setPeriod('since_launch')}
                className={`rounded px-2.5 py-1 font-medium transition-colors duration-150 ${
                  filters.period === 'since_launch' && !filters.week
                    ? 'bg-[#E34234] text-white'
                    : 'text-[#687078] hover:text-[#202124]'
                }`}
              >
                Since Launch (8 Wks)
              </button>
              <button
                type="button"
                onClick={() => setPeriod('all_16_weeks')}
                className={`rounded px-2.5 py-1 font-medium transition-colors duration-150 ${
                  filters.period === 'all_16_weeks' && !filters.week
                    ? 'bg-[#E34234] text-white'
                    : 'text-[#687078] hover:text-[#202124]'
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
              className={`rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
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
              className={`rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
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
              className={`rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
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
              className={`rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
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
                className={`rounded-md border border-[#E7E2DC] bg-white px-2 py-1 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
              />
              <span className="text-[#93999E]">to</span>
              <input
                type="date"
                aria-label="End date"
                value={filters.endDate}
                onChange={(e) => updateFilter('endDate', e.target.value)}
                className={`rounded-md border border-[#E7E2DC] bg-white px-2 py-1 text-xs text-[#202124] ${FILTER_CONTROL_CLASS}`}
              />
            </div>

            {hasActiveOverride && (
              <button
                type="button"
                onClick={handleReset}
                className={`inline-flex items-center gap-1 rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#202124] ${SECONDARY_BUTTON_CLASS}`}
              >
                <RotateCcw className="h-3 w-3" />
                Reset
              </button>
            )}

            {dateError && (
              <span className="text-xs font-medium text-[#B83225]">{dateError}</span>
            )}
          </div>
        </header>

        {/* Page Container */}
        <main className="mx-auto w-full max-w-[1600px] flex-1 p-4 sm:p-6">
          {dateError ? (
            <div className="rounded-lg border border-[#B83225]/35 bg-[#FFF4F1] p-6 text-sm text-[#922B21]">
              Invalid date selection: {dateError} Adjust Start Date or End Date or click Reset.
            </div>
          ) : (
            <PageTransition routeKey={location.pathname}>{children}</PageTransition>
          )}
        </main>

        {/* Back to Top */}
        <button
          type="button"
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          aria-label="Back to top"
          className={`fixed bottom-5 left-5 z-30 inline-flex h-9 w-9 items-center justify-center rounded-full border border-[#E7E2DC] bg-white text-[#687078] shadow-sm transition-[opacity,transform,border-color,color] duration-200 hover:border-[#E34234] hover:text-[#E34234] lg:left-auto lg:right-5 ${
            hasScrolled ? 'opacity-100 translate-y-0 pointer-events-auto' : 'opacity-0 translate-y-2 pointer-events-none'
          }`}
        >
          <ArrowUp className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
