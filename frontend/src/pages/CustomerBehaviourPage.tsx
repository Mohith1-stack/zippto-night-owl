import { useCallback, useMemo } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertCircle, Layers, Moon, Repeat, Sun, Users } from 'lucide-react';
import { getChartAnimationProps } from '../animations/animationUtils';
import { STAGGER_CONFIG } from '../animations/motionConfig';
import { buildStaggerStyle } from '../animations/transitions';
import { MOTION_VARIANTS } from '../animations/variants';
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
import {
  formatINR,
  formatINRCompact,
  formatNumber,
  formatPercent,
  formatSignedINR,
  toScalarNumber,
} from '../lib/format';
import {
  fetchCustomerCohorts,
  fetchCustomerOverlap,
  fetchCustomerRetention,
  fetchCustomerRfm,
  fetchCustomerSegments,
} from '../services/api';
import type {
  ChannelPartitionRow,
  CohortSummaryRow,
  OverlapGroupStats,
  RfmSegmentRow,
} from '../types/analytics';

interface CohortRow {
  cohort_week: number;
  cohort_size: number;
  offsets: Record<number, number>;
}

const SEGMENT_COLORS = ['#E34234', '#4775A8', '#16835D', '#93999E'];

export default function CustomerBehaviourPage() {
  const { filters, periodSummaryLabel } = useFilters();

  const custFetcher = useCallback((s: AbortSignal) => fetchCustomerRetention(filters, s), [filters]);
  const overlapFetcher = useCallback((s: AbortSignal) => fetchCustomerOverlap(filters, s), [filters]);
  const segFetcher = useCallback((s: AbortSignal) => fetchCustomerSegments(filters, s), [filters]);
  const rfmFetcher = useCallback((s: AbortSignal) => fetchCustomerRfm(filters, s), [filters]);
  const cohortFetcher = useCallback((s: AbortSignal) => fetchCustomerCohorts(filters, s), [filters]);

  const custQ = useApiQuery(custFetcher);
  const ovQ = useApiQuery(overlapFetcher);
  const segQ = useApiQuery(segFetcher);
  const rfmQ = useApiQuery(rfmFetcher);
  const cohQ = useApiQuery(cohortFetcher);

  const cohortMatrix = useMemo(() => {
    const raw = cohQ.data?.matrix ?? [];
    const byCohort = new Map<number, CohortRow>();
    let maxOffset = 0;
    for (const r of raw) {
      maxOffset = Math.max(maxOffset, r.week_offset);
      const existing = byCohort.get(r.cohort_week);
      if (existing) {
        existing.offsets[r.week_offset] = r.retention_pct;
      } else {
        byCohort.set(r.cohort_week, {
          cohort_week: r.cohort_week,
          cohort_size: r.cohort_size,
          offsets: { [r.week_offset]: r.retention_pct },
        });
      }
    }
    return {
      rows: Array.from(byCohort.values()).sort((a, b) => a.cohort_week - b.cohort_week),
      offsets: Array.from({ length: maxOffset + 1 }, (_, i) => i),
    };
  }, [cohQ.data]);

  const overlapCols: ColumnDef<OverlapGroupStats>[] = useMemo(
    () => [
      { key: 'group', header: 'Customer Population', render: (r) => <span className="font-semibold text-[#202124]">{r.group}</span> },
      { key: 'customers', header: 'Customers', align: 'right', render: (r) => `${formatNumber(r.customers)} (${formatPercent(r.customer_share_pct)})` },
      { key: 'daytime_active_customers', header: 'Daytime Active', align: 'right', render: (r) => formatNumber(r.daytime_active_customers) },
      { key: 'daytime_conversion_pct', header: 'Day Conv %', align: 'right', render: (r) => formatPercent(r.daytime_conversion_pct) },
      { key: 'daytime_orders_per_customer', header: 'Day Orders / User', align: 'right', render: (r) => <span className="font-semibold text-[#E34234]">{r.daytime_orders_per_customer.toFixed(4)}</span> },
      { key: 'daytime_gmv_per_customer', header: 'Day GMV / User', align: 'right', render: (r) => formatINR(r.daytime_gmv_per_customer, true) },
      { key: 'daytime_aov', header: 'Day AOV', align: 'right', render: (r) => formatINR(r.daytime_aov, true) },
      { key: 'repeat_daytime_pct', header: 'Day Repeat %', align: 'right', render: (r) => formatPercent(r.repeat_daytime_pct) },
    ],
    [],
  );

  const segmentCols: ColumnDef<ChannelPartitionRow>[] = useMemo(
    () => [
      { key: 'segment', header: 'Behavioural Segment', render: (r) => <span className="font-semibold text-[#202124]">{r.segment}</span> },
      { key: 'customers', header: 'Customers', align: 'right', sortValue: (r) => r.customers, render: (r) => `${formatNumber(r.customers)} (${r.customer_share_pct.toFixed(1)}%)` },
      { key: 'delivered_orders', header: 'Orders', align: 'right', sortValue: (r) => r.delivered_orders, render: (r) => formatNumber(r.delivered_orders) },
      { key: 'gmv', header: 'Gross GMV', align: 'right', sortValue: (r) => r.gmv, render: (r) => formatINR(r.gmv) },
      { key: 'net_gmv', header: 'Net GMV', align: 'right', sortValue: (r) => r.net_gmv, render: (r) => formatINR(r.net_gmv) },
      { key: 'aov', header: 'AOV', align: 'right', sortValue: (r) => r.aov, render: (r) => formatINR(r.aov, true) },
      { key: 'orders_per_customer', header: 'Orders / User', align: 'right', sortValue: (r) => r.orders_per_customer, render: (r) => r.orders_per_customer.toFixed(2) },
      { key: 'night_order_share_pct', header: 'Night %', align: 'right', render: (r) => formatPercent(r.night_order_share_pct, 1) },
      {
        key: 'variable_contribution_margin',
        header: 'Var CM (Before Store)',
        align: 'right',
        sortValue: (r) => r.variable_contribution_margin,
        render: (r) => (
          <span className={r.variable_contribution_margin >= 0 ? 'text-[#16835D] font-medium' : 'text-[#B83225]'}>
            {formatSignedINR(r.variable_contribution_margin, false)}
          </span>
        ),
      },
    ],
    [],
  );

  const rfmCols: ColumnDef<RfmSegmentRow>[] = useMemo(
    () => [
      { key: 'rfm_segment', header: 'RFM Segment', render: (r) => <span className="font-semibold text-[#202124]">{r.rfm_segment}</span> },
      { key: 'rule_summary', header: 'Quintile Rule', render: (r) => <span className="text-[11px] font-mono text-[#687078]">{r.rule_summary}</span> },
      { key: 'customers', header: 'Buyers', align: 'right', sortValue: (r) => r.customers, render: (r) => `${formatNumber(r.customers)} (${r.buyer_share_pct.toFixed(1)}%)` },
      { key: 'avg_recency_days', header: 'Avg Recency', align: 'right', render: (r) => `${r.avg_recency_days.toFixed(1)}d` },
      { key: 'avg_frequency', header: 'Avg Freq', align: 'right', render: (r) => r.avg_frequency.toFixed(2) },
      { key: 'avg_monetary', header: 'Avg Spend', align: 'right', render: (r) => formatINR(r.avg_monetary, true) },
      { key: 'night_buyer_share_pct', header: 'Night Buyer %', align: 'right', render: (r) => formatPercent(r.night_buyer_share_pct, 1) },
    ],
    [],
  );

  const cohortSummaryCols: ColumnDef<CohortSummaryRow>[] = useMemo(
    () => [
      { key: 'cohort_week', header: 'Cohort', render: (r) => <span className="font-semibold text-[#202124]">Week {r.cohort_week}</span> },
      { key: 'week_start', header: 'Week Start', render: (r) => r.week_start },
      { key: 'cohort_size', header: 'Cohort Size', align: 'right', render: (r) => formatNumber(r.cohort_size) },
      {
        key: 'week1_retention_pct',
        header: 'Wk +1 Ret %',
        align: 'right',
        render: (r) => (r.week1_retention_pct !== null ? `${r.week1_retention_pct.toFixed(1)}%` : <Badge tone="neutral">Not Eligible</Badge>),
      },
      {
        key: 'week2_retention_pct',
        header: 'Wk +2 Ret %',
        align: 'right',
        render: (r) => (r.week2_retention_pct !== null ? `${r.week2_retention_pct.toFixed(1)}%` : <Badge tone="neutral">Not Eligible</Badge>),
      },
      { key: 'repeat_purchase_pct', header: 'Repeat Purchase %', align: 'right', render: (r) => <span className="text-[#16835D] font-medium">{r.repeat_purchase_pct.toFixed(1)}%</span> },
      { key: 'reactivated_users', header: 'Reactivated', align: 'right', render: (r) => formatNumber(r.reactivated_users) },
    ],
    [],
  );

  const error = custQ.error || ovQ.error || segQ.error || rfmQ.error || cohQ.error;
  const loading = custQ.loading || ovQ.loading || segQ.loading || rfmQ.loading || cohQ.loading;

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          custQ.refetch();
          ovQ.refetch();
          segQ.refetch();
          rfmQ.refetch();
          cohQ.refetch();
        }}
      />
    );
  }
  if (loading || !custQ.data || !ovQ.data || !segQ.data || !rfmQ.data || !cohQ.data) {
    return <PageSkeleton cards={5} />;
  }

  const { summary, frequency_distribution, weekly_new_vs_returning } = custQ.data;
  const ovData = ovQ.data;
  const segData = segQ.data;
  const rfmData = rfmQ.data;
  const cohData = cohQ.data;

  const repeatPie = [
    { name: 'Repeat Night Buyers (>=2 orders)', value: summary.repeat_night_customers, color: CHART_COLORS.accent },
    { name: 'One-Time Night Buyers (1 order)', value: summary.one_time_night_customers, color: CHART_COLORS.slate },
  ];

  const nightGroup = ovData.night_vs_non_night[0];
  const nonNightGroup = ovData.night_vs_non_night[1];

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard
          staggerIndex={0}
          label="Total Assigned Customers"
          value={formatNumber(summary.total_customers)}
          description={filters.city ? `${filters.city} users (incl. 0-order)` : 'Full customer base'}
          period={periodSummaryLabel}
          icon={<Users className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={1}
          label="Night Buyers (>=1 Order)"
          value={formatNumber(summary.night_customers)}
          comparison={`${((summary.night_customers / Math.max(1, summary.total_customers)) * 100).toFixed(1)}% penetration`}
          description={`${formatNumber(summary.total_night_orders)} total night orders`}
          tone="accent"
          icon={<Moon className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={2}
          label="Repeat Night Buyers (>=2)"
          value={formatNumber(summary.repeat_night_customers)}
          comparison={`One-time: ${formatNumber(summary.one_time_night_customers)}`}
          description={`High-freq (>=${segData.high_frequency_threshold_orders}): ${formatNumber(segData.night_depth_segments[2]?.customers ?? 0)}`}
          icon={<Repeat className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={3}
          label="Night Repeat Rate"
          value={formatPercent(summary.night_repeat_rate_pct)}
          description="Repeat buyers / Night buyers"
          tone="positive"
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={4}
          label="Daytime Orders / Night Buyer"
          value={nightGroup ? nightGroup.daytime_orders_per_customer.toFixed(4) : '—'}
          comparison={nonNightGroup ? `Non-night: ${nonNightGroup.daytime_orders_per_customer.toFixed(4)}` : undefined}
          description="Observational overlap (non-causal)"
          icon={<Sun className="h-4 w-4" />}
        />
      </div>

      {/* Section 1: Day/Night Overlap Question */}
      <RevealSection immediate>
      <Card
        title="Daytime Activity of Night vs Non-Night Customers"
        subtitle={ovData.causal_caveat}
        action={<Badge tone="warning">Observational / Selection Caveat</Badge>}
      >
        <div className="space-y-4">
          <DataTable
            rows={ovData.night_vs_non_night}
            columns={overlapCols}
            rowKey={(r) => r.group}
          />
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 pt-2">
            <div className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-4">
              <div className="mb-2 text-xs font-semibold text-[#202124]">
                Channel Overlap Partition (Mutually Exclusive · N = {formatNumber(segData.total_customers)})
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={segData.channel_segments} margin={{ top: 8, right: 16, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="segment"
                      stroke={CHART_COLORS.axis}
                      fontSize={10}
                      interval={0}
                      tickFormatter={(v: string) => v.replace(' customers', '').replace('delivered ', '')}
                    />
                    <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                      formatter={(v) => [formatNumber(toScalarNumber(v)), 'Customers']}
                    />
                    <Bar dataKey="customers" radius={[4, 4, 0, 0]} maxBarSize={52} {...getChartAnimationProps()}>
                      {segData.channel_segments.map((s, idx) => (
                        <Cell key={s.segment} fill={SEGMENT_COLORS[idx % SEGMENT_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-4">
              <div className="mb-2 text-xs font-semibold text-[#202124]">
                Gross GMV &amp; Order Frequency by Channel Segment
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={segData.channel_segments} margin={{ top: 8, right: 16, left: 6, bottom: 5 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="segment"
                      stroke={CHART_COLORS.axis}
                      fontSize={10}
                      interval={0}
                      tickFormatter={(v: string) => v.replace(' customers', '').replace('delivered ', '')}
                    />
                    <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => formatINRCompact(Number(v))} />
                    <Tooltip
                      contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                      formatter={(v) => [formatINR(toScalarNumber(v)), 'Gross GMV']}
                    />
                    <Bar dataKey="gmv" fill={CHART_COLORS.positive} radius={[4, 4, 0, 0]} maxBarSize={52} {...getChartAnimationProps()} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      </Card>
      </RevealSection>

      {/* Section 2: Behavioural Segmentation Tables */}
      <Card
        title="Behavioural Customer Segmentation"
        subtitle={`High-frequency night threshold derived empirically at P90 (>=${segData.high_frequency_threshold_orders} night orders). ${segData.accounting_note}`}
        action={<Layers className="h-4 w-4 text-[#E34234]" />}
      >
        <div className="space-y-4">
          <DataTable
            rows={[...segData.channel_segments, ...segData.night_depth_segments]}
            columns={segmentCols}
            rowKey={(r) => r.segment}
          />
        </div>
      </Card>

      {/* Section 3: Existing Repeat + Frequency Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card title="One-Time vs Repeat Night Users" subtitle="Split of customers with >=1 night delivered order">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={repeatPie}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={3}
                  {...getChartAnimationProps()}
                >
                  {repeatPie.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => formatNumber(toScalarNumber(v))}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Night Order Frequency Distribution"
          subtitle={`P25=${segData.night_frequency_quantiles.p25} · Median=${segData.night_frequency_quantiles.p50} · P75=${segData.night_frequency_quantiles.p75} · P90=${segData.night_frequency_quantiles.p90}`}
          className="lg:col-span-2"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={frequency_distribution} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="bucket" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [formatNumber(toScalarNumber(v)), 'Customers']}
                />
                <Bar dataKey="customers" fill={CHART_COLORS.accent} radius={[5, 5, 0, 0]} maxBarSize={56} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Section 4: Cohort Retention + Cohort Size + Weekly Returning Trend */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Weekly New vs Returning Night Customers"
          subtitle="Active night buyers per week split by acquisition vs repeat"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekly_new_vs_returning} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="week_num" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="returning_night_customers" name="Returning Night" stackId="cust" fill={CHART_COLORS.positive} maxBarSize={44} {...getChartAnimationProps()} />
                <Bar dataKey="new_night_customers" name="New Night" stackId="cust" fill={CHART_COLORS.accent} radius={[4, 4, 0, 0]} maxBarSize={44} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Night Acquisition Cohort Sizes & Reactivation"
          subtitle={`Strictly eligibility-aware through Week ${cohData.max_observable_week}`}
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cohData.cohort_summaries} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="cohort_week" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="cohort_size" name="Cohort Size" fill={CHART_COLORS.slate} radius={[4, 4, 0, 0]} maxBarSize={42} {...getChartAnimationProps()} />
                <Bar dataKey="reactivated_users" name="Reactivated Users" fill={CHART_COLORS.warning} radius={[4, 4, 0, 0]} maxBarSize={42} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card
        title="Weekly Night Cohort Retention Matrix (%)"
        subtitle="Only eligible future weeks displayed; blank cells denote unelapsed observation periods (never misclassified as churn)"
      >
        <div className="space-y-4">
          <div className="overflow-x-auto">
            <table className="min-w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E7E2DC] text-[11px] text-[#687078] uppercase">
                  <th className="px-3 py-2 text-left">Cohort Week</th>
                  <th className="px-3 py-2 text-right">Cohort Size</th>
                  {cohortMatrix.offsets.map((off) => (
                    <th key={off} className="px-3 py-2 text-center">
                      {off === 0 ? 'Wk 0' : `+${off}`}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7E2DC]">
                {cohortMatrix.rows.map((row) => (
                  <tr key={row.cohort_week}>
                    <td className="px-3 py-2 font-semibold text-[#202124]">Week {row.cohort_week}</td>
                    <td className="px-3 py-2 text-right tabular-nums text-[#687078]">
                      {formatNumber(row.cohort_size)}
                    </td>
                    {cohortMatrix.offsets.map((off, cellIdx) => {
                      const pct = row.offsets[off];
                      if (pct === undefined) {
                        return (
                          <td key={off} className="px-3 py-2 text-center text-[#93999E] bg-[#F8F6F2]/60" title="Future period not yet eligible">
                            —
                          </td>
                        );
                      }
                      const alpha = off === 0 ? 0.28 : Math.min(0.25, 0.06 + pct / 240);
                      return (
                        <td
                          key={off}
                          className={`px-3 py-2 text-center font-medium tabular-nums text-[#202124] border border-[#FFFFFF] ${MOTION_VARIANTS.heatmapCell}`}
                          style={{
                            ...buildStaggerStyle(cellIdx, STAGGER_CONFIG.heatmapStepMs, STAGGER_CONFIG.heatmapMaxMs),
                            backgroundColor: `rgba(227, 66, 52, ${alpha.toFixed(2)})`,
                          }}
                        >
                          {pct.toFixed(1)}%
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <DataTable
            rows={cohData.cohort_summaries}
            columns={cohortSummaryCols}
            rowKey={(r) => String(r.cohort_week)}
          />
        </div>
      </Card>

      {/* Section 5: Supplementary RFM Segmentation */}
      <Card
        title="Supplementary Empirical RFM Analysis"
        subtitle={`As of ${rfmData.as_of_date} across ${formatNumber(rfmData.active_buyers)} active buyers (${formatNumber(rfmData.zero_order_customers)} zero-order users excluded from buyer quintiles)`}
        action={
          <Badge tone="neutral">
            <AlertCircle className="h-3 w-3" />
            Supplementary Heuristic
          </Badge>
        }
      >
        <div className="space-y-4">
          <div className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] px-3.5 py-2.5 text-xs text-[#687078]">
            {rfmData.disclaimer}
          </div>
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-4">
              <div className="mb-2 text-xs font-semibold text-[#202124]">RFM Segment Sizes (Active Buyers)</div>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rfmData.segments} margin={{ top: 8, right: 16, left: 0, bottom: 18 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="rfm_segment" stroke={CHART_COLORS.axis} fontSize={10} angle={-15} textAnchor="end" height={46} />
                    <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                      formatter={(v) => [formatNumber(toScalarNumber(v)), 'Buyers']}
                    />
                    <Bar dataKey="customers" fill={CHART_COLORS.accent} radius={[4, 4, 0, 0]} maxBarSize={42} {...getChartAnimationProps()} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-lg border border-[#E7E2DC] bg-[#F8F6F2] p-4">
              <div className="mb-2 text-xs font-semibold text-[#202124]">Buyer Recency Distribution (Days Since Latest Order)</div>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rfmData.recency_histogram} margin={{ top: 8, right: 16, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="bucket" stroke={CHART_COLORS.axis} fontSize={11} />
                    <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                      formatter={(v) => [formatNumber(toScalarNumber(v)), 'Buyers']}
                    />
                    <Bar dataKey="customers" fill={CHART_COLORS.slate} radius={[4, 4, 0, 0]} maxBarSize={44} {...getChartAnimationProps()} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <DataTable
            rows={rfmData.segments}
            columns={rfmCols}
            rowKey={(r) => r.rfm_segment}
          />
        </div>
      </Card>
    </div>
  );
}
