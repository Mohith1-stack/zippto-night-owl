import { useCallback, useMemo, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertCircle,
  Calendar,
  Cpu,
  MapPin,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { getChartAnimationProps } from '../animations/animationUtils';
import { RevealSection } from '../components/motion/RevealSection';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { DataTable, type ColumnDef } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { KpiCard } from '../components/ui/KpiCard';
import { PageSkeleton } from '../components/ui/Skeleton';
import { CHART_COLORS } from '../config/navigation';
import { useFilters } from '../context/filterStore';
import { useApiQuery } from '../hooks/useApiQuery';
import { formatNumber, formatPercent, toScalarNumber } from '../lib/format';
import {
  fetchForecastCities,
  fetchForecastHistory,
  fetchForecastModelPerformance,
  fetchForecastOverview,
} from '../services/api';
import type {
  BacktestMetricRow,
  ForecastHorizon,
  ForecastScenario,
} from '../types/analytics';

const CITY_COLORS: Record<string, string> = {
  Bengaluru: '#E34234',
  Mumbai: '#4775A8',
  Gurugram: '#16835D',
  Hyderabad: '#C78727',
};

export default function ForecastingPage() {
  const { filters, updateFilter } = useFilters();
  const [horizonDays, setHorizonDays] = useState<ForecastHorizon>(28);
  const [scenario, setScenario] = useState<ForecastScenario>('baseline');

  const cityScope = filters.city || undefined;

  const fcFetcher = useCallback(
    (s: AbortSignal) => fetchForecastOverview({ city: cityScope, horizonDays, scenario }, s),
    [cityScope, horizonDays, scenario],
  );
  const fcCitiesFetcher = useCallback(
    (s: AbortSignal) => fetchForecastCities({ horizonDays, scenario }, s),
    [horizonDays, scenario],
  );
  const perfFetcher = useCallback((s: AbortSignal) => fetchForecastModelPerformance(s), []);
  const histFetcher = useCallback((s: AbortSignal) => fetchForecastHistory(cityScope, s), [cityScope]);

  const fcQ = useApiQuery(fcFetcher);
  const citiesQ = useApiQuery(fcCitiesFetcher);
  const perfQ = useApiQuery(perfFetcher);
  const histQ = useApiQuery(histFetcher);

  const error = fcQ.error || citiesQ.error || perfQ.error || histQ.error;
  const loading = fcQ.loading || citiesQ.loading || perfQ.loading || histQ.loading;

  const combinedSeries = useMemo(() => {
    if (!histQ.data || !fcQ.data) return [];
    const histPts = histQ.data.daily_history.map((h) => ({
      date: h.date,
      actual_orders: h.night_orders,
      forecast_orders: null as number | null,
      pi_80_band: null as [number, number] | null,
      pi_95_band: null as [number, number] | null,
    }));
    const fcPts = fcQ.data.daily_forecasts.map((f) => ({
      date: f.date,
      actual_orders: null as number | null,
      forecast_orders: f.point_forecast,
      pi_80_band: [f.pi_80_low, f.pi_80_high] as [number, number],
      pi_95_band: [f.pi_95_low, f.pi_95_high] as [number, number],
    }));
    return [...histPts, ...fcPts];
  }, [histQ.data, fcQ.data]);

  const intervalSeries = useMemo(() => {
    if (!fcQ.data) return [];
    return fcQ.data.daily_forecasts.map((f) => ({
      date: f.date,
      weekday: f.weekday.slice(0, 3),
      label: `${f.date.slice(5)} (${f.weekday.slice(0, 3)})`,
      point_forecast: f.point_forecast,
      pi_95_base: f.pi_95_low,
      pi_95_span: Math.max(0, f.pi_95_high - f.pi_95_low),
      pi_80_base: f.pi_80_low,
      pi_80_span: Math.max(0, f.pi_80_high - f.pi_80_low),
      pi_95_width: Number((f.pi_95_high - f.pi_95_low).toFixed(1)),
      pi_80_width: Number((f.pi_80_high - f.pi_80_low).toFixed(1)),
      pi_80_low: f.pi_80_low,
      pi_80_high: f.pi_80_high,
      pi_95_low: f.pi_95_low,
      pi_95_high: f.pi_95_high,
    }));
  }, [fcQ.data]);

  const weeklyCombined = useMemo(() => {
    if (!histQ.data || !fcQ.data) return [];
    const histW = histQ.data.weekly_trend.map((w) => ({
      label: `Hist Wk ${w.week_num}`,
      historical: w.night_orders,
      forecast: null as number | null,
    }));
    const fcW = fcQ.data.weekly_forecasts.map((w) => ({
      label: `Fcst +Wk ${w.forecast_week}`,
      historical: null as number | null,
      forecast: w.total_point_rounded,
    }));
    return [...histW, ...fcW];
  }, [histQ.data, fcQ.data]);

  const modelCols: ColumnDef<BacktestMetricRow>[] = useMemo(
    () => [
      {
        key: 'display_name',
        header: 'Candidate Model',
        sortValue: (r) => r.display_name,
        render: (r) => (
          <div className="flex items-center gap-2">
            <span className="font-medium text-[#202124]">{r.display_name}</span>
            {r.model_name === perfQ.data?.selected_model && (
              <Badge tone="positive">Selected</Badge>
            )}
          </div>
        ),
      },
      {
        key: 'mae',
        header: 'MAE',
        align: 'right',
        sortValue: (r) => r.mae,
        render: (r) => r.mae.toFixed(2),
      },
      {
        key: 'rmse',
        header: 'RMSE',
        align: 'right',
        sortValue: (r) => r.rmse,
        render: (r) => r.rmse.toFixed(2),
      },
      {
        key: 'wape_pct',
        header: 'WAPE %',
        align: 'right',
        sortValue: (r) => r.wape_pct,
        render: (r) => <span className="font-semibold text-[#202124]">{r.wape_pct.toFixed(2)}%</span>,
      },
      {
        key: 'mase',
        header: 'MASE',
        align: 'right',
        sortValue: (r) => r.mase,
        render: (r) => r.mase.toFixed(3),
      },
      {
        key: 'bias',
        header: 'Bias',
        align: 'right',
        sortValue: (r) => r.bias,
        render: (r) => (
          <span className={Math.abs(r.bias) > 10 ? 'text-[#C78727]' : 'text-[#16835D]'}>
            {r.bias >= 0 ? '+' : ''}
            {r.bias.toFixed(2)}
          </span>
        ),
      },
      {
        key: 'pi_80_coverage_pct',
        header: '80% PI Cov',
        align: 'right',
        render: (r) => (r.pi_80_coverage_pct !== null ? `${r.pi_80_coverage_pct.toFixed(1)}%` : '—'),
      },
      {
        key: 'pi_95_coverage_pct',
        header: '95% PI Cov',
        align: 'right',
        render: (r) => (r.pi_95_coverage_pct !== null ? `${r.pi_95_coverage_pct.toFixed(1)}%` : '—'),
      },
    ],
    [perfQ.data?.selected_model],
  );

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          fcQ.refetch();
          citiesQ.refetch();
          perfQ.refetch();
          histQ.refetch();
        }}
      />
    );
  }
  if (loading || !fcQ.data || !citiesQ.data || !perfQ.data || !histQ.data) {
    return <PageSkeleton cards={6} />;
  }

  const fc = fcQ.data;
  const fcCities = citiesQ.data;
  const perf = perfQ.data;
  const hist = histQ.data;
  const sum = fc.summary;

  return (
    <div className="space-y-6">
      {/* Forecast Controls & Baseline Assumption Banner */}
      <div className="flex flex-col justify-between gap-4 rounded-md border border-[#E7E2DC] border-l-[3px] border-l-[#E34234] bg-[#FFFFFF] p-4 shadow-sm lg:flex-row lg:items-center">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={scenario === 'baseline' ? 'accent' : 'warning'}>
              {scenario === 'baseline'
                ? `Historical Projection (Cutoff ${fc.training_end_date})`
                : 'Supplementary Sensitivity Scenario (Non-Causal)'}
            </Badge>
            <Badge tone="neutral">{fc.model_version}</Badge>
            <Badge tone="positive">
              City Sum Reconciled: {fcCities.reconciled_total_equals_city_sum ? 'True' : 'False'}
            </Badge>
          </div>
          <p className="text-xs text-[#687078]">
            Training Window: <strong>{fc.training_start_date}</strong> to <strong>{fc.training_end_date}</strong> ({fc.training_days} days; pre-launch zero nights excluded) · Historical Forecast Horizon: <strong>{fc.forecast_start_date}</strong> to <strong>{fc.forecast_end_date}</strong> ({fc.horizon_days} days) · Cumulative PIs from full simulated paths
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <div className="inline-flex rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-0.5 text-xs">
            {([7, 14, 21, 28] as ForecastHorizon[]).map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setHorizonDays(h)}
                className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                  horizonDays === h ? 'bg-[#E34234] text-white' : 'text-[#687078] hover:text-[#202124]'
                }`}
              >
                {h}d
              </button>
            ))}
          </div>

          <select
            aria-label="Select forecast scenario"
            value={scenario}
            onChange={(e) => setScenario(e.target.value as ForecastScenario)}
            className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] px-2.5 py-1.5 text-xs text-[#202124] focus:border-[#E34234] focus:outline-none"
          >
            <option value="baseline">Baseline Projection</option>
            <option value="promo_expiry_minus_10pct">Scenario: -10% Promo Expiry</option>
            <option value="growth_plus_10pct">Scenario: +10% Awareness Growth</option>
          </select>
        </div>
      </div>

      {/* Top 6 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          staggerIndex={0}
          label={`Forecast Orders (${fc.horizon_days}d)`}
          value={formatNumber(sum.total_forecast_orders_rounded)}
          comparison={`80% PI [${formatNumber(sum.pi_80_total_low)}, ${formatNumber(sum.pi_80_total_high)}]`}
          description={`95% PI [${formatNumber(sum.pi_95_total_low)}, ${formatNumber(sum.pi_95_total_high)}]`}
          tone="accent"
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={1}
          label="Expected Weekly Demand"
          value={formatNumber(sum.expected_weekly_orders, 1)}
          description={`${fc.horizon_days / 7} projected weeks`}
          period={fc.city_scope}
          icon={<Calendar className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={2}
          label="Highest Demand City"
          value={sum.highest_demand_city}
          comparison={
            fcCities.city_totals[0]
              ? `${formatNumber(fcCities.city_totals[0].total_point_rounded)} orders (${formatPercent(fcCities.city_totals[0].share_pct)})`
              : undefined
          }
          description="City-level additive share"
          icon={<MapPin className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={3}
          label="Avg Daily Night Demand"
          value={sum.avg_daily_orders.toFixed(1)}
          description="00:00–03:59 IST orders/day"
        />
        <KpiCard
          staggerIndex={4}
          label="Selected Forecast Model"
          value={fc.selected_model === 'seasonal_naive' ? 'Seasonal Naive' : fc.selected_model}
          comparison={`MASE: ${sum.backtest_mase.toFixed(3)}`}
          description="Lowest out-of-sample WAPE"
          tone="positive"
          icon={<Cpu className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={5}
          label="Historical Backtest Error"
          value={`${sum.backtest_wape_pct.toFixed(2)}% WAPE`}
          comparison={`MAE: ${sum.backtest_mae.toFixed(2)} | RMSE: ${sum.backtest_rmse.toFixed(2)}`}
          description={`${perf.num_folds} chronological 7d folds`}
        />
      </div>

      {/* Charts 1 & 2 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Historical Night Demand vs Projection"
          subtitle={`Vertical line marks the ${fc.forecast_start_date} training cutoff boundary`}
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={combinedSeries} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="date" stroke={CHART_COLORS.axis} fontSize={10} minTickGap={22} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <ReferenceLine
                  x={fc.forecast_start_date}
                  stroke={CHART_COLORS.warning}
                  strokeDasharray="4 4"
                  label={{ value: 'Forecast Start', fill: CHART_COLORS.warning, fontSize: 10, position: 'insideTopRight' }}
                />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="actual_orders"
                  name="Observed Night Orders"
                  stroke="#202124"
                  strokeWidth={2}
                  dot={false}
                  {...getChartAnimationProps({ duration: 480, begin: 0 })}
                />
                <Line
                  type="monotone"
                  dataKey="forecast_orders"
                  name="Forecast Night Orders"
                  stroke={CHART_COLORS.accent}
                  strokeWidth={2.5}
                  strokeDasharray="5 3"
                  dot={false}
                  {...getChartAnimationProps({ duration: 550, begin: 340 })}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Daily Projection with 80% & 95% Prediction Intervals"
          subtitle="Nonnegative predictive count intervals via Gamma-Poisson / empirical dispersion simulation"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={intervalSeries} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" stroke={CHART_COLORS.axis} fontSize={10} minTickGap={18} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(val, name, props) => {
                    const p = (props as { payload?: (typeof intervalSeries)[number] } | undefined)?.payload;
                    if (!p) return [String(val ?? ''), String(name ?? '')];
                    if (name === 'Point Forecast') return [formatNumber(p.point_forecast, 1), 'Point Forecast'];
                    if (name === '95% Upper') return [`[${p.pi_95_low.toFixed(1)}, ${p.pi_95_high.toFixed(1)}]`, '95% Prediction Interval'];
                    if (name === '80% Upper') return [`[${p.pi_80_low.toFixed(1)}, ${p.pi_80_high.toFixed(1)}]`, '80% Prediction Interval'];
                    return [String(val ?? ''), String(name ?? '')];
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area
                  type="monotone"
                  dataKey="pi_95_high"
                  name="95% Upper"
                  stroke="rgba(227,66,52,0.22)"
                  fill="rgba(227,66,52,0.08)"
                  {...getChartAnimationProps({ duration: 520, begin: 200 })}
                />
                <Area
                  type="monotone"
                  dataKey="pi_80_high"
                  name="80% Upper"
                  stroke="rgba(227,66,52,0.45)"
                  fill="rgba(227,66,52,0.18)"
                  {...getChartAnimationProps({ duration: 520, begin: 200 })}
                />
                <Line
                  type="monotone"
                  dataKey="pi_95_low"
                  name="95% Lower"
                  stroke="rgba(227,66,52,0.3)"
                  strokeDasharray="3 3"
                  dot={false}
                  {...getChartAnimationProps({ duration: 520, begin: 200 })}
                />
                <Line
                  type="monotone"
                  dataKey="pi_80_low"
                  name="80% Lower"
                  stroke="rgba(227,66,52,0.5)"
                  strokeDasharray="2 2"
                  dot={false}
                  {...getChartAnimationProps({ duration: 520, begin: 200 })}
                />
                <Line
                  type="monotone"
                  dataKey="point_forecast"
                  name="Point Forecast"
                  stroke="#E34234"
                  strokeWidth={2.5}
                  dot={{ r: 2.5, fill: CHART_COLORS.accent }}
                  {...getChartAnimationProps({ duration: 600, begin: 80 })}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts 3, 4, 5 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card
          title="City-Wise Forecast Comparison"
          subtitle="Click a city bar or use the top filter to inspect a single city"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={fcCities.city_totals} margin={{ top: 10, right: 12, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [formatNumber(toScalarNumber(v)), 'Forecast Orders']}
                />
                <Bar
                  dataKey="total_point_rounded"
                  radius={[5, 5, 0, 0]}
                  maxBarSize={48}
                  {...getChartAnimationProps()}
                  onClick={(data) => {
                    const c = (data as { city?: string } | undefined)?.city;
                    if (c === 'Bengaluru' || c === 'Mumbai' || c === 'Gurugram' || c === 'Hyderabad') {
                      updateFilter('city', filters.city === c ? '' : c);
                    }
                  }}
                >
                  {fcCities.city_totals.map((c) => (
                    <Cell
                      key={c.city}
                      fill={CITY_COLORS[c.city] ?? CHART_COLORS.accent}
                      fillOpacity={!filters.city || filters.city === c.city ? 1 : 0.35}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title={`Daily Night Orders (${fc.forecast_start_date} to ${fc.forecast_end_date})`}
          subtitle="Predicted daily night orders by weekday cadence"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={intervalSeries} margin={{ top: 10, right: 12, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" stroke={CHART_COLORS.axis} fontSize={9} minTickGap={16} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [formatNumber(toScalarNumber(v), 1), 'Point Forecast']}
                />
                <Bar dataKey="point_forecast" fill={CHART_COLORS.accent} radius={[3, 3, 0, 0]} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Weekly Night Demand Comparison"
          subtitle="8 observed launch weeks vs 4 forecast weeks"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyCombined} margin={{ top: 10, right: 12, left: 0, bottom: 16 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" stroke={CHART_COLORS.axis} fontSize={10} angle={-20} textAnchor="end" height={44} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="historical" name="Historical" fill="#202124" radius={[4, 4, 0, 0]} {...getChartAnimationProps()} />
                <Bar dataKey="forecast" name="Forecast" fill={CHART_COLORS.accent} radius={[4, 4, 0, 0]} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts 6 & 7: Model Performance & Uncertainty */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Rolling-Origin Model Backtest Comparison (WAPE %)"
          subtitle={`${perf.num_folds} chronological 7-day folds (min train ${perf.min_train_days}d); lower WAPE indicates higher accuracy`}
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={perf.overall_comparison}
                layout="vertical"
                margin={{ top: 8, right: 24, left: 10, bottom: 5 }}
              >
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <YAxis type="category" dataKey="display_name" width={195} stroke={CHART_COLORS.axis} fontSize={10} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [`${toScalarNumber(v).toFixed(3)}%`, 'Out-of-Sample WAPE']}
                />
                <Bar dataKey="wape_pct" radius={[0, 5, 5, 0]} maxBarSize={26} {...getChartAnimationProps()}>
                  {perf.overall_comparison.map((m) => (
                    <Cell
                      key={m.model_name}
                      fill={m.model_name === perf.selected_model ? CHART_COLORS.positive : CHART_COLORS.slate}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Prediction Interval Span & Weekday Cadence"
          subtitle="Daily 80% & 95% prediction interval span (orders) across the forecast horizon"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={intervalSeries} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" stroke={CHART_COLORS.axis} fontSize={10} minTickGap={16} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="pi_95_width" name="95% Interval Width (Orders)" stroke={CHART_COLORS.warning} strokeWidth={2} dot={false} {...getChartAnimationProps()} />
                <Line type="monotone" dataKey="pi_80_width" name="80% Interval Width (Orders)" stroke={CHART_COLORS.accent} strokeWidth={2} dot={false} {...getChartAnimationProps()} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Backtesting Comparison Table */}
      <RevealSection>
      <Card
        title="Out-of-Sample Rolling-Origin Backtest Leaderboard"
        subtitle={perf.selection_rationale}
      >
        <DataTable
          rows={perf.overall_comparison}
          columns={modelCols}
          rowKey={(r) => r.model_name}
        />
      </Card>
      </RevealSection>

      {/* Assumptions, Diagnostics & Limitations */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Model Assumptions & Operating Policy"
          subtitle="Conditions under which the baseline projection holds"
          action={<AlertCircle className="h-4 w-4 text-[#E34234]" />}
        >
          <ul className="space-y-2 text-xs text-[#687078]">
            {fc.assumptions.map((a) => (
              <li key={a} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#E34234]" />
                <span>{a}</span>
              </li>
            ))}
          </ul>
          <div className="mt-4 rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-3 text-xs text-[#687078]">
            <strong className="text-[#202124]">Exploratory Diagnostics ({hist.total_days} post-launch days):</strong>{' '}
            {hist.diagnostics.map((d) => (
              <span key={d.scope} className="mr-3 inline-block">
                {d.scope}: μ={d.mean_daily_orders}, Var/Mean={d.dispersion_ratio_var_over_mean.toFixed(2)}
              </span>
            ))}
          </div>
        </Card>

        <Card
          title="Forecast Limitations & Prediction Interval Explanation"
          subtitle="Why short history requires wide empirical uncertainty bounds"
          action={<ShieldAlert className="h-4 w-4 text-[#C78727]" />}
        >
          <ul className="space-y-2 text-xs text-[#687078]">
            {fc.limitations.map((l) => (
              <li key={l} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#C78727]" />
                <span>{l}</span>
              </li>
            ))}
          </ul>
          <div className="mt-4 rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-3 text-xs text-[#687078]">
            <strong>Interval Distinction:</strong> The shaded bands are{' '}
            <strong>prediction intervals for future daily order counts</strong> (incorporating daily count dispersion), not narrow confidence intervals for the historical mean.
          </div>
        </Card>
      </div>
    </div>
  );
}
