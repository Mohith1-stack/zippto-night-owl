import { useCallback, useMemo } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  Clock,
  IndianRupee,
  Moon,
  Repeat,
  ShoppingBag,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { ErrorState } from '../components/ui/ErrorState';
import { KpiCard } from '../components/ui/KpiCard';
import { PageSkeleton } from '../components/ui/Skeleton';
import { CHART_COLORS } from '../config/navigation';
import { useFilters } from '../context/filterStore';
import { useApiQuery } from '../hooks/useApiQuery';
import {
  formatINR,
  formatINRCompact,
  formatNumber,
  formatPercent,
  formatPValue,
  formatSignedINR,
  toScalarNumber,
} from '../lib/format';
import {
  fetchCities,
  fetchExperimentSummary,
  fetchExperimentWeekly,
  fetchNightDay,
  fetchOverview,
  fetchTrends,
} from '../services/api';

export default function OverviewPage() {
  const { filters, periodSummaryLabel } = useFilters();

  const overviewFetcher = useCallback((s: AbortSignal) => fetchOverview(filters, s), [filters]);
  const nightDayFetcher = useCallback((s: AbortSignal) => fetchNightDay(filters, s), [filters]);
  const citiesFetcher = useCallback((s: AbortSignal) => fetchCities(filters, s), [filters]);
  const trendsFetcher = useCallback((s: AbortSignal) => fetchTrends(filters, s), [filters]);
  const expFetcher = useCallback(
    (s: AbortSignal) => fetchExperimentSummary(filters.city || undefined, s),
    [filters.city],
  );
  const expWeeklyFetcher = useCallback(
    (s: AbortSignal) => fetchExperimentWeekly(filters.city || undefined, s),
    [filters.city],
  );

  const ovQ = useApiQuery(overviewFetcher);
  const ndQ = useApiQuery(nightDayFetcher);
  const cityQ = useApiQuery(citiesFetcher);
  const trQ = useApiQuery(trendsFetcher);
  const expQ = useApiQuery(expFetcher);
  const expWkQ = useApiQuery(expWeeklyFetcher);

  const loading = ovQ.loading || ndQ.loading || cityQ.loading || trQ.loading;
  const error = ovQ.error || ndQ.error || cityQ.error || trQ.error;

  const nightSegment = useMemo(
    () => ndQ.data?.find((d) => d.day_part === 'Night') ?? null,
    [ndQ.data],
  );
  const daySegment = useMemo(
    () => ndQ.data?.find((d) => d.day_part === 'Day') ?? null,
    [ndQ.data],
  );
  const worstNightCity = useMemo(() => {
    if (!cityQ.data || cityQ.data.length === 0) return null;
    return [...cityQ.data].sort((a, b) => a.night_cm_per_order - b.night_cm_per_order)[0];
  }, [cityQ.data]);

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          ovQ.refetch();
          ndQ.refetch();
          cityQ.refetch();
          trQ.refetch();
        }}
      />
    );
  }

  if (loading || !ovQ.data) {
    return <PageSkeleton cards={7} />;
  }

  const ov = ovQ.data;
  const ndData = ndQ.data ?? [];
  const cities = cityQ.data ?? [];
  const daily = trQ.data?.daily ?? [];
  const weekly = trQ.data?.weekly ?? [];
  const exp = expQ.data;
  const expWk = expWkQ.data;

  const sharePie = [
    { name: 'Night (00:00-03:59)', value: ov.night_orders, color: CHART_COLORS.accent },
    { name: 'Day (04:00-23:59)', value: ov.day_orders, color: CHART_COLORS.cyan },
  ];

  const nightLossMaking = nightSegment ? nightSegment.contribution_margin_per_order < 0 : false;
  const cmTone =
    ov.contribution_margin_per_order > 0
      ? 'positive'
      : ov.contribution_margin_per_order < 0
        ? 'negative'
        : 'neutral';

  return (
    <div className="space-y-6">
      {/* Top Business Verdict Banner */}
      <div
        className={`flex flex-col justify-between gap-4 rounded-xl border p-4 sm:flex-row sm:items-center ${
          nightLossMaking
            ? 'border-[#F87171]/35 bg-[#191420]'
            : 'border-[#22C55E]/35 bg-[#10201D]'
        }`}
      >
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={nightLossMaking ? 'negative' : 'positive'}>
              {nightLossMaking ? 'NIGHT OPERATIONS MARGIN-NEGATIVE' : 'NIGHT OPERATIONS MARGIN-POSITIVE'}
            </Badge>
            <span className="text-xs text-slate-400">
              Scope: {filters.city || 'All 4 Cities'} · {periodSummaryLabel}
            </span>
          </div>
          <p className="text-sm font-medium text-slate-100">
            {nightSegment ? (
              <>
                Night orders (00:00–03:59 IST) generate{' '}
                <span className={nightSegment.contribution_margin_per_order < 0 ? 'text-[#F87171] font-semibold' : 'text-[#22C55E] font-semibold'}>
                  {formatSignedINR(nightSegment.contribution_margin_per_order, true)}/order
                </span>{' '}
                ({formatINR(nightSegment.contribution_margin)} total) vs Day orders at{' '}
                <span className="text-[#22C55E] font-semibold">
                  {daySegment ? `${formatSignedINR(daySegment.contribution_margin_per_order, true)}/order` : '—'}
                </span>
                .
              </>
            ) : (
              'No Night orders in the selected filter slice; review fixed store-night costs in Unit Economics.'
            )}
          </p>
        </div>
        {exp && (
          <div className="shrink-0 rounded-lg border border-[#243149] bg-[#111A2B] px-3.5 py-2 text-xs">
            <div className="text-slate-400">Free-Delivery Experiment</div>
            <div className="mt-0.5 font-semibold text-slate-100 tabular-nums">
              +{exp.primary_outcome.rel_lift_pct.toFixed(2)}% frequency lift ·{' '}
              <span className={exp.secondary_outcomes.variable_cm_per_user.abs_diff < 0 ? 'text-[#F87171]' : 'text-[#22C55E]'}>
                {formatSignedINR(exp.secondary_outcomes.variable_cm_per_user.abs_diff, true)} var CM/user
              </span>
            </div>
          </div>
        )}
      </div>

      {/* 7 Top KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        <KpiCard
          label="Delivered Orders"
          value={formatNumber(ov.delivered_orders)}
          description={`${formatNumber(ov.unique_customers)} unique buyers`}
          period={filters.week ? `Wk ${filters.week}` : filters.period === 'since_launch' ? 'Since Launch' : 'Filtered'}
          icon={<ShoppingBag className="h-4 w-4" />}
        />
        <KpiCard
          label="Net GMV"
          value={formatINRCompact(ov.net_gmv)}
          comparison={`Gross ${formatINRCompact(ov.gross_gmv)}`}
          description={`Refunds: ${formatINRCompact(ov.refunded_gmv)} (${formatPercent(ov.refund_rate_pct)})`}
          icon={<IndianRupee className="h-4 w-4" />}
        />
        <KpiCard
          label="Average Order Value"
          value={formatINR(ov.aov_gross_gmv, true)}
          description="Gross delivered GMV / orders"
          period="Gross Basis"
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          label="Contribution / Order"
          value={formatSignedINR(ov.contribution_margin_per_order, true)}
          comparison={`Total: ${formatINRCompact(ov.total_contribution_margin)}`}
          description={
            nightSegment && daySegment
              ? `Night ${formatSignedINR(nightSegment.contribution_margin_per_order)} | Day ${formatSignedINR(daySegment.contribution_margin_per_order)}`
              : 'Net rev - rider - pkg - store'
          }
          tone={cmTone}
          icon={ov.contribution_margin_per_order >= 0 ? <TrendingUp className="h-4 w-4" /> : <TrendingDown className="h-4 w-4" />}
        />
        <KpiCard
          label="Night Order Share"
          value={formatPercent(ov.night_share_pct)}
          comparison={`${formatNumber(ov.night_orders)} night orders`}
          description="00:00–03:59 IST window"
          tone="accent"
          icon={<Moon className="h-4 w-4" />}
        />
        <KpiCard
          label="Night Repeat Rate"
          value={formatPercent(ov.night_repeat_rate_pct)}
          comparison={`All-day repeat: ${formatPercent(ov.repeat_rate_pct)}`}
          description="2+ vs 1+ night buyers"
          icon={<Repeat className="h-4 w-4" />}
        />
        <KpiCard
          label="On-Time Delivery"
          value={formatPercent(ov.on_time_pct)}
          description="Delivered <= promised mins"
          tone={ov.on_time_pct >= 85 ? 'positive' : 'warning'}
          icon={<Clock className="h-4 w-4" />}
        />
      </div>

      {/* Main Charts Row 1: A & B */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="A. Night vs Day Contribution Margin"
          subtitle="CM per delivered order (INR) & segment totals including ₹2,300 store-night fixed costs"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ndData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="day_part" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke="#475569" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(value, name) => [
                    name === 'CM / Order'
                      ? formatSignedINR(toScalarNumber(value), true)
                      : formatINR(toScalarNumber(value)),
                    String(name ?? ''),
                  ]}
                />
                <Bar dataKey="contribution_margin_per_order" name="CM / Order" radius={[6, 6, 0, 0]} maxBarSize={72} isAnimationActive={false}>
                  {ndData.map((entry) => (
                    <Cell
                      key={entry.day_part}
                      fill={entry.contribution_margin_per_order >= 0 ? CHART_COLORS.positive : CHART_COLORS.negative}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
            {ndData.map((seg) => (
              <div key={seg.day_part} className="rounded-lg border border-[#243149] bg-[#0B1220] p-3">
                <div className="text-slate-400">{seg.day_part} Segment Total CM</div>
                <div
                  className={`mt-0.5 text-sm font-semibold tabular-nums ${
                    seg.contribution_margin >= 0 ? 'text-[#22C55E]' : 'text-[#F87171]'
                  }`}
                >
                  {formatINR(seg.contribution_margin)}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-400">
                  {formatNumber(seg.delivered_orders)} orders · {formatSignedINR(seg.contribution_margin_per_order, true)}/order
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card
          title="B. Daily Delivered Orders over Time"
          subtitle="Day vs Night daily order volume across the selected period"
        >
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={daily} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="order_date" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={24} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="day_orders"
                  name="Day Orders"
                  stackId="1"
                  stroke={CHART_COLORS.cyan}
                  fill={CHART_COLORS.cyan}
                  fillOpacity={0.25}
                  isAnimationActive={false}
                />
                <Area
                  type="monotone"
                  dataKey="night_orders"
                  name="Night Orders"
                  stackId="1"
                  stroke={CHART_COLORS.accent}
                  fill={CHART_COLORS.accent}
                  fillOpacity={0.55}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts Row 2: C & D */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="C. Daily Net GMV Trend"
          subtitle="Gross delivered GMV less linked refunds (INR)"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={daily} margin={{ top: 10, right: 16, left: 10, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="order_date" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={24} />
                <YAxis
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${(Number(v) / 1e5).toFixed(0)}L`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatINR(toScalarNumber(v)), 'Net GMV']}
                />
                <Area
                  type="monotone"
                  dataKey="net_gmv"
                  name="Net GMV"
                  stroke={CHART_COLORS.positive}
                  fill={CHART_COLORS.positive}
                  fillOpacity={0.18}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="D. City Performance (Net GMV & Night Margin)"
          subtitle="Ranked by Net GMV with Night CM per order comparison"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={cities} margin={{ top: 10, right: 16, left: 8, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis
                  yAxisId="left"
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${(Number(v) / 1e7).toFixed(1)}Cr`}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${v}`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(value, name) => [
                    name === 'Net GMV'
                      ? formatINR(toScalarNumber(value))
                      : formatSignedINR(toScalarNumber(value), true),
                    String(name ?? ''),
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="net_gmv" name="Net GMV" fill={CHART_COLORS.accent} radius={[5, 5, 0, 0]} maxBarSize={48} isAnimationActive={false} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="night_cm_per_order"
                  name="Night CM / Order"
                  stroke={CHART_COLORS.warning}
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: CHART_COLORS.warning }}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Charts Row 3: E & F */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card
          title="E. Night vs Day Order Share"
          subtitle="Share of delivered orders by IST window"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={sharePie}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={56}
                  outerRadius={86}
                  paddingAngle={3}
                  isAnimationActive={false}
                >
                  {sharePie.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(val) => formatNumber(toScalarNumber(val))}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="F. Weekly Night Demand & Margin Trend"
          subtitle="Weekly Night orders alongside allocated Night Contribution Margin"
          className="lg:col-span-2"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={weekly} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="week_num" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
                <YAxis yAxisId="left" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${(Number(v) / 1e5).toFixed(1)}L`}
                />
                <ReferenceLine yAxisId="right" y={0} stroke="#475569" strokeDasharray="3 3" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="night_orders" name="Night Orders" fill={CHART_COLORS.accent} radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="night_cm"
                  name="Night CM (INR)"
                  stroke={CHART_COLORS.negative}
                  strokeWidth={2}
                  dot={{ r: 3.5 }}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Evidence-Based Business Insights */}
      <Card
        title="Evidence-Based Business Insights"
        subtitle="Computed directly from backend analytical services and statistical inference engines"
        elevated
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3 text-xs">
          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Night vs Day Unit Economics</div>
            <div className="text-sm font-semibold tabular-nums text-[#F87171]">
              Night CM/order: {nightSegment ? formatSignedINR(nightSegment.contribution_margin_per_order, true) : '—'}
            </div>
            <p className="text-slate-400">
              Compared against Day CM/order of{' '}
              <span className="text-[#22C55E] font-medium">
                {daySegment ? formatSignedINR(daySegment.contribution_margin_per_order, true) : '—'}
              </span>
              . Night store fixed costs (₹2,300/store-night) plus elevated late-night rider payouts outweigh gross profit.
            </p>
          </div>

          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Worst City by Night Margin</div>
            <div className="text-sm font-semibold tabular-nums text-[#F87171]">
              {worstNightCity
                ? `${worstNightCity.city}: ${formatSignedINR(worstNightCity.night_cm_per_order, true)}/order`
                : '—'}
            </div>
            <p className="text-slate-400">
              {worstNightCity
                ? `Total night CM of ${formatINR(worstNightCity.night_contribution_margin)} across ${formatNumber(worstNightCity.night_orders)} night orders due to low store utilization.`
                : 'No city breakdown available.'}
            </p>
          </div>

          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Customer Habit Signal</div>
            <div className="text-sm font-semibold tabular-nums text-[#8B7CFF]">
              Night Repeat Rate: {formatPercent(ov.night_repeat_rate_pct)}
            </div>
            <p className="text-slate-400">
              Proportion of post-launch night buyers who placed 2 or more delivered night orders (all-day repeat rate:{' '}
              {formatPercent(ov.repeat_rate_pct)}).
            </p>
          </div>

          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Free-Delivery Frequency Lift</div>
            <div className="text-sm font-semibold tabular-nums text-[#22C55E]">
              {exp
                ? `+${exp.primary_outcome.rel_lift_pct.toFixed(2)}% (p = ${formatPValue(exp.primary_outcome.permutation_p_value)})`
                : 'Loading...'}
            </div>
            <p className="text-slate-400">
              {exp
                ? `95% CI: [${exp.primary_outcome.rel_ci_95_low.toFixed(2)}%, ${exp.primary_outcome.rel_ci_95_high.toFixed(2)}%]. Treatment ${exp.primary_outcome.treatment_mean.toFixed(4)} vs Control ${exp.primary_outcome.control_mean.toFixed(4)} orders/user.`
                : 'Checking randomized experiment readout.'}
            </p>
          </div>

          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Experiment Margin Impact</div>
            <div className="text-sm font-semibold tabular-nums text-[#F87171]">
              {exp
                ? `${formatSignedINR(exp.secondary_outcomes.variable_cm_per_user.abs_diff, true)} variable CM / assigned user`
                : 'Loading...'}
            </div>
            <p className="text-slate-400">
              {exp
                ? `95% CI: [${formatSignedINR(exp.secondary_outcomes.variable_cm_per_user.ci_95_low, true)}, ${formatSignedINR(exp.secondary_outcomes.variable_cm_per_user.ci_95_high, true)}], p = ${formatPValue(exp.secondary_outcomes.variable_cm_per_user.p_value)}. Waiving fees lowered variable margin per order.`
                : 'Calculating variable contribution difference.'}
            </p>
          </div>

          <div className="rounded-lg border border-[#243149] bg-[#111A2B] p-4 space-y-1">
            <div className="font-semibold text-slate-300">Novelty Decay Over 8 Weeks</div>
            <div className="text-sm font-semibold tabular-nums text-[#FBBF24]">
              {expWk
                ? `Wk 1-2 lift +${expWk.early_vs_late_comparison.early_wks_1_2_orders_per_user_lift.toFixed(4)} -> Wk 7-8 ${expWk.early_vs_late_comparison.late_wks_7_8_orders_per_user_lift.toFixed(4)}`
                : 'Loading...'}
            </div>
            <p className="text-slate-400">
              {expWk
                ? `Joint Treatment x Week Wald p = ${formatPValue(expWk.interaction_model_clustered.joint_wald_p_value)} (linear slope p = ${formatPValue(expWk.linear_decay_model_clustered.treat_x_week_p_value)}).`
                : 'Evaluating weekly Treatment x Week interactions.'}
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
