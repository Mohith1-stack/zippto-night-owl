import { useCallback, useMemo } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Clock, Moon, RotateCcw, Sun } from 'lucide-react';
import { getChartAnimationProps } from '../animations/animationUtils';
import { STAGGER_CONFIG } from '../animations/motionConfig';
import { buildStaggerStyle } from '../animations/transitions';
import { MOTION_VARIANTS } from '../animations/variants';
import { RevealSection } from '../components/motion/RevealSection';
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
  formatNumber,
  formatPercent,
  formatSignedINR,
  toScalarNumber,
} from '../lib/format';
import { fetchHourly, fetchNightDay, fetchTrends } from '../services/api';

function heatColor(ratio: number, positiveGood = true): string {
  const clamped = Math.max(0, Math.min(1, ratio));
  if (positiveGood) {
    const alpha = 0.06 + clamped * 0.24;
    return `rgba(227, 66, 52, ${alpha.toFixed(2)})`;
  }
  const alpha = 0.06 + clamped * 0.26;
  return `rgba(184, 50, 37, ${alpha.toFixed(2)})`;
}

export default function NightDayPage() {
  const { filters, periodSummaryLabel } = useFilters();

  const ndFetcher = useCallback((s: AbortSignal) => fetchNightDay(filters, s), [filters]);
  const hrFetcher = useCallback((s: AbortSignal) => fetchHourly(filters, s), [filters]);
  const trFetcher = useCallback((s: AbortSignal) => fetchTrends(filters, s), [filters]);

  const ndQ = useApiQuery(ndFetcher);
  const hrQ = useApiQuery(hrFetcher);
  const trQ = useApiQuery(trFetcher);

  const loading = ndQ.loading || hrQ.loading || trQ.loading;
  const error = ndQ.error || hrQ.error || trQ.error;

  const night = useMemo(() => ndQ.data?.find((d) => d.day_part === 'Night') ?? null, [ndQ.data]);
  const day = useMemo(() => ndQ.data?.find((d) => d.day_part === 'Day') ?? null, [ndQ.data]);

  const totalOrders = (night?.delivered_orders ?? 0) + (day?.delivered_orders ?? 0);
  const nightShare = totalOrders ? ((night?.delivered_orders ?? 0) / totalOrders) * 100 : 0;

  const hoursWithLabels = useMemo(() => {
    const byKey = new Map((hrQ.data?.by_hour ?? []).map((h) => [h.hour_key, h]));
    return Array.from({ length: 24 }, (_, hour_key) => {
      const existing = byKey.get(hour_key);
      if (existing) {
        return {
          ...existing,
          hour_label: `${String(hour_key).padStart(2, '0')}:00`,
        };
      }
      const isNight = hour_key >= 0 && hour_key < 4;
      return {
        hour_key,
        day_part: isNight ? 'Night' : 'Day',
        hour_band: isNight ? `0${hour_key}:00-0${hour_key}:59 (Night)` : '04:00-05:59 (Off-Hours)',
        delivered_orders: 0,
        gross_gmv: 0,
        refunded_gmv: 0,
        refund_rate_pct: 0,
        aov_gross_gmv: 0,
        on_time_pct: 0,
        net_rev_per_order: 0,
        rider_cost_per_order: 0,
        cm_per_order: 0,
        hour_label: `${String(hour_key).padStart(2, '0')}:00`,
      };
    });
  }, [hrQ.data]);

  const maxOrders = useMemo(
    () => Math.max(1, ...hoursWithLabels.map((h) => h.delivered_orders)),
    [hoursWithLabels],
  );
  const maxRefund = useMemo(
    () => Math.max(0.1, ...hoursWithLabels.map((h) => h.refund_rate_pct)),
    [hoursWithLabels],
  );

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          ndQ.refetch();
          hrQ.refetch();
          trQ.refetch();
        }}
      />
    );
  }
  if (loading || !ndQ.data || !hrQ.data || !trQ.data) {
    return <PageSkeleton cards={4} />;
  }

  return (
    <div className="space-y-6">
      {/* IST Window Notice */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E7E2DC] bg-white px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="accent">IST Classification Boundary</Badge>
          <span className="text-[#202124]">
            <strong>Night:</strong> 00:00:00 to 03:59:59 Asia/Kolkata · <strong>Day:</strong> 04:00:00 to 23:59:59 Asia/Kolkata
          </span>
        </div>
        <span className="text-[#687078]">
          {filters.city || 'All 4 Cities'} · {periodSummaryLabel}
        </span>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Night Order Share"
          value={formatPercent(nightShare)}
          comparison={`${formatNumber(night?.delivered_orders ?? 0)} Night vs ${formatNumber(day?.delivered_orders ?? 0)} Day`}
          description="Share of delivered orders"
          tone="accent"
          icon={<Moon className="h-4 w-4" />}
        />
        <KpiCard
          label="Night vs Day AOV"
          value={formatINR(night?.aov_gross_gmv ?? 0, true)}
          comparison={`Day AOV: ${formatINR(day?.aov_gross_gmv ?? 0, true)}`}
          description="Gross GMV per delivered order"
          icon={<Sun className="h-4 w-4" />}
        />
        <KpiCard
          label="On-Time % (Night vs Day)"
          value={formatPercent(night?.on_time_pct ?? 0)}
          comparison={`Day On-Time: ${formatPercent(day?.on_time_pct ?? 0)}`}
          description="Delivered <= promised minutes"
          tone={(night?.on_time_pct ?? 0) >= 85 ? 'positive' : 'warning'}
          icon={<Clock className="h-4 w-4" />}
        />
        <KpiCard
          label="Refund Rate (Night vs Day)"
          value={formatPercent(night?.refund_rate_pct ?? 0)}
          comparison={`Day Refund Rate: ${formatPercent(day?.refund_rate_pct ?? 0)}`}
          description="Linked refunds / delivered GMV"
          tone={(night?.refund_rate_pct ?? 0) > (day?.refund_rate_pct ?? 0) ? 'negative' : 'positive'}
          icon={<RotateCcw className="h-4 w-4" />}
        />
      </div>

      {/* 1 & 2 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card
          title="24-Hour Order Distribution (IST)"
          subtitle="Pale vermilion region highlights the 00:00–03:59 IST night window"
          className="lg:col-span-2"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hoursWithLabels} margin={{ top: 12, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceArea x1="00:00" x2="03:00" fill={CHART_COLORS.vermilionLight} fillOpacity={0.75} />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatNumber(toScalarNumber(v)), 'Orders']}
                />
                <Bar dataKey="delivered_orders" radius={[4, 4, 0, 0]} {...getChartAnimationProps()}>
                  {hoursWithLabels.map((h) => (
                    <Cell
                      key={h.hour_key}
                      fill={h.day_part === 'Night' ? CHART_COLORS.accent : CHART_COLORS.cyan}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Night vs Day Order Volume" subtitle="Segment order counts and CM totals">
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ndQ.data} margin={{ top: 12, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="day_part" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatNumber(toScalarNumber(v)), 'Delivered Orders']}
                />
                <Bar dataKey="delivered_orders" radius={[6, 6, 0, 0]} maxBarSize={72} {...getChartAnimationProps()}>
                  {ndQ.data.map((row) => (
                    <Cell
                      key={row.day_part}
                      fill={row.day_part === 'Night' ? CHART_COLORS.accent : CHART_COLORS.cyan}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* 3, 4, 5, 6 */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Hourly Gross AOV (IST)" subtitle="Average basket size by hour of order placement">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hoursWithLabels} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceArea x1="00:00" x2="03:00" fill={CHART_COLORS.vermilionLight} fillOpacity={0.75} />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={14} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatINR(toScalarNumber(v), true), 'AOV']}
                />
                <Line type="monotone" dataKey="aov_gross_gmv" stroke={CHART_COLORS.accent} strokeWidth={2.5} dot={{ r: 2.5 }} {...getChartAnimationProps()} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Hourly Contribution Margin / Order (IST)" subtitle="Fixed store-night costs allocated across active night store-orders">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hoursWithLabels} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceArea x1="00:00" x2="03:00" fill={CHART_COLORS.vermilionLight} fillOpacity={0.65} />
                <ReferenceLine y={0} stroke="#D5CFC7" />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={14} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatSignedINR(toScalarNumber(v), true), 'CM / Order']}
                />
                <Bar dataKey="cm_per_order" radius={[4, 4, 0, 0]} {...getChartAnimationProps()}>
                  {hoursWithLabels.map((h) => (
                    <Cell
                      key={h.hour_key}
                      fill={h.cm_per_order >= 0 ? CHART_COLORS.positive : CHART_COLORS.negative}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Hourly On-Time Delivery % (IST)" subtitle="Delivered within promised minutes">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hoursWithLabels} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceArea x1="00:00" x2="03:00" fill={CHART_COLORS.vermilionLight} fillOpacity={0.75} />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={14} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} domain={[70, 100]} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatPercent(toScalarNumber(v)), 'On-Time %']}
                />
                <Line type="monotone" dataKey="on_time_pct" stroke={CHART_COLORS.positive} strokeWidth={2.5} dot={{ r: 2.5 }} {...getChartAnimationProps()} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Hourly Refund Rate % (IST)" subtitle="Classified by parent order placement time in IST">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hoursWithLabels} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceArea x1="00:00" x2="03:00" fill={CHART_COLORS.vermilionLight} fillOpacity={0.75} />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={14} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatPercent(toScalarNumber(v)), 'Refund Rate']}
                />
                <Line type="monotone" dataKey="refund_rate_pct" stroke={CHART_COLORS.warning} strokeWidth={2.5} dot={{ r: 2.5 }} {...getChartAnimationProps()} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* 7. Weekly Night Demand Trend */}
      <RevealSection>
      <Card title="Weekly Night Demand Trend" subtitle="Weekly night order volume vs daytime orders">
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trQ.data.weekly} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="week_num" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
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
              <Line type="monotone" dataKey="night_orders" name="Night Orders" stroke={CHART_COLORS.accent} strokeWidth={2.5} {...getChartAnimationProps()} />
              <Line type="monotone" dataKey="day_orders" name="Day Orders" stroke={CHART_COLORS.cyan} strokeWidth={2} {...getChartAnimationProps()} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>
      </RevealSection>

      {/* Hourly Heatmap Matrix */}
      <RevealSection staggerIndex={1}>
      <Card
        title="24-Hour Operational Intensity Heatmap (IST)"
        subtitle="Explicit 00:00 and 04:00 IST Night Owl boundary shown across all operational metrics"
      >
        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-xs">
            <thead>
              <tr className="border-b border-[#E7E2DC] bg-[#F8F6F2] text-[11px] text-[#687078] uppercase">
                <th className="px-3 py-2 text-left">Hour (IST)</th>
                <th className="px-3 py-2 text-left">Window</th>
                <th className="px-3 py-2 text-right">Orders</th>
                <th className="px-3 py-2 text-right">Gross AOV</th>
                <th className="px-3 py-2 text-right">Rider Cost</th>
                <th className="px-3 py-2 text-right">On-Time %</th>
                <th className="px-3 py-2 text-right">Refund %</th>
                <th className="px-3 py-2 text-right">CM / Order</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E7E2DC]">
              {hoursWithLabels.map((h, idx) => {
                const isNight = h.day_part === 'Night';
                const boundaryMark =
                  h.hour_key === 0
                    ? ' · 00:00 START'
                    : h.hour_key === 4
                      ? ' · 04:00 END'
                      : '';
                return (
                  <tr
                    key={h.hour_key}
                    className={
                      h.hour_key === 4
                        ? 'border-t-2 border-[#E34234]'
                        : isNight
                          ? 'bg-[#FFF4F1]'
                          : ''
                    }
                  >
                    <td className="px-3 py-2 font-mono font-medium text-[#202124]">
                      {h.hour_label}
                      {boundaryMark && (
                        <span className="ml-2 text-[10px] font-sans font-semibold text-[#E34234]">
                          {boundaryMark}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <Badge tone={isNight ? 'accent' : 'neutral'}>{h.day_part}</Badge>
                    </td>
                    <td
                      className={`px-3 py-2 text-right font-medium text-[#202124] tabular-nums ${MOTION_VARIANTS.heatmapCell}`}
                      style={{
                        ...buildStaggerStyle(idx, STAGGER_CONFIG.heatmapStepMs, STAGGER_CONFIG.heatmapMaxMs),
                        backgroundColor: heatColor(h.delivered_orders / maxOrders, true),
                      }}
                    >
                      {formatNumber(h.delivered_orders)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums text-[#202124]">
                      {formatINR(h.aov_gross_gmv, true)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums text-[#687078]">
                      {formatINR(h.rider_cost_per_order, true)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums text-[#202124]">
                      {formatPercent(h.on_time_pct)}
                    </td>
                    <td
                      className="px-3 py-2 text-right tabular-nums text-[#202124]"
                      style={{ backgroundColor: heatColor(h.refund_rate_pct / maxRefund, false) }}
                    >
                      {formatPercent(h.refund_rate_pct)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right font-semibold tabular-nums ${
                        h.cm_per_order < 0 ? 'text-[#B83225]' : 'text-[#16835D]'
                      }`}
                    >
                      {formatSignedINR(h.cm_per_order, true)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
      </RevealSection>
    </div>
  );
}
