import { useCallback, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckCircle2, IndianRupee, Package, Store, Truck, AlertTriangle } from 'lucide-react';
import { getChartAnimationProps } from '../animations/animationUtils';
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
import { fetchUnitEconomics } from '../services/api';
import type { EconRow, StoreNightSummaryItem } from '../types/analytics';

interface WaterfallBar {
  step: string;
  range: [number, number];
  actualValue: number;
  fill: string;
}

function buildWaterfallData(row: EconRow): WaterfallBar[] {
  const grossGoodsMargin = row.gmv * 0.22;
  const discountMarginDrag = -(grossGoodsMargin - row.gross_profit);
  const netRev = row.net_revenue;
  const afterRider = netRev - row.rider_costs;
  const afterPkg = afterRider - row.packaging_costs;
  const finalCm = row.contribution_margin;

  const makeRange = (prev: number, next: number): [number, number] => [
    Math.min(prev, next),
    Math.max(prev, next),
  ];

  return [
    {
      step: 'Goods Margin (22%)',
      range: [0, grossGoodsMargin],
      actualValue: grossGoodsMargin,
      fill: CHART_COLORS.slate,
    },
    {
      step: 'Discount Drag (22%)',
      range: makeRange(grossGoodsMargin, row.gross_profit),
      actualValue: discountMarginDrag,
      fill: CHART_COLORS.vermilionDeep,
    },
    {
      step: 'Delivery Fee Rev',
      range: makeRange(row.gross_profit, netRev),
      actualValue: row.delivery_fee_revenue,
      fill: CHART_COLORS.positive,
    },
    {
      step: 'Net Revenue',
      range: [0, netRev],
      actualValue: netRev,
      fill: CHART_COLORS.charcoal,
    },
    {
      step: 'Rider Costs',
      range: makeRange(netRev, afterRider),
      actualValue: -row.rider_costs,
      fill: CHART_COLORS.vermilion,
    },
    {
      step: 'Packaging Costs',
      range: makeRange(afterRider, afterPkg),
      actualValue: -row.packaging_costs,
      fill: CHART_COLORS.warning,
    },
    {
      step: 'Night Store Fixed',
      range: makeRange(afterPkg, finalCm),
      actualValue: -row.night_store_costs,
      fill: CHART_COLORS.vermilionDark,
    },
    {
      step: 'Contribution Margin',
      range: [Math.min(0, finalCm), Math.max(0, finalCm)],
      actualValue: finalCm,
      fill: finalCm >= 0 ? CHART_COLORS.positive : CHART_COLORS.vermilion,
    },
  ];
}

export default function UnitEconomicsPage() {
  const { filters, periodSummaryLabel } = useFilters();
  const [waterfallSegment, setWaterfallSegment] = useState<'Night' | 'Day'>('Night');
  const [tableTab, setTableTab] = useState<'day_vs_night' | 'by_city' | 'by_hour_band'>('by_city');

  const ueFetcher = useCallback((s: AbortSignal) => fetchUnitEconomics(filters, s), [filters]);
  const ueQ = useApiQuery(ueFetcher);

  const nightRow = useMemo(
    () => ueQ.data?.day_vs_night.find((d) => d.segment === 'Night') ?? null,
    [ueQ.data],
  );
  const dayRow = useMemo(
    () => ueQ.data?.day_vs_night.find((d) => d.segment === 'Day') ?? null,
    [ueQ.data],
  );

  const activeWaterfallRow = waterfallSegment === 'Night' ? nightRow ?? dayRow : dayRow ?? nightRow;
  const waterfallData = useMemo(
    () => (activeWaterfallRow ? buildWaterfallData(activeWaterfallRow) : []),
    [activeWaterfallRow],
  );

  const costCompositionData = useMemo(() => {
    if (!ueQ.data) return [];
    return ueQ.data.day_vs_night.map((d) => ({
      segment: d.segment,
      rider_per_order: d.rider_cost_per_order,
      packaging_per_order: d.packaging_cost_per_order,
      store_per_order: d.delivered_orders ? d.night_store_costs / d.delivered_orders : 0,
    }));
  }, [ueQ.data]);

  const econColumns: ColumnDef<EconRow>[] = useMemo(
    () => [
      {
        key: 'segment',
        header: 'Segment',
        sortValue: (r) => r.segment,
        render: (r) => <span className="font-semibold text-[#202124]">{r.segment}</span>,
      },
      {
        key: 'delivered_orders',
        header: 'Orders',
        align: 'right',
        sortValue: (r) => r.delivered_orders,
        render: (r) => formatNumber(r.delivered_orders),
      },
      {
        key: 'gmv',
        header: 'Gross GMV',
        align: 'right',
        sortValue: (r) => r.gmv,
        render: (r) => formatINR(r.gmv),
      },
      {
        key: 'discounts',
        header: 'Discounts',
        align: 'right',
        sortValue: (r) => r.discounts,
        render: (r) => `${formatINR(r.discounts)} (${formatPercent(r.discount_pct_of_gmv, 1)})`,
      },
      {
        key: 'gross_profit',
        header: 'Goods Margin (22%)',
        align: 'right',
        sortValue: (r) => r.gross_profit,
        render: (r) => formatINR(r.gross_profit),
      },
      {
        key: 'delivery_fee_revenue',
        header: 'Delivery Fees',
        align: 'right',
        sortValue: (r) => r.delivery_fee_revenue,
        render: (r) => formatINR(r.delivery_fee_revenue),
      },
      {
        key: 'net_revenue',
        header: 'Net Revenue',
        align: 'right',
        sortValue: (r) => r.net_revenue,
        render: (r) => <span className="font-medium text-[#202124]">{formatINR(r.net_revenue)}</span>,
      },
      {
        key: 'rider_costs',
        header: 'Rider Costs',
        align: 'right',
        sortValue: (r) => r.rider_costs,
        render: (r) => `${formatINR(r.rider_costs)} (${formatINR(r.rider_cost_per_order, true)}/ord)`,
      },
      {
        key: 'packaging_costs',
        header: 'Packaging',
        align: 'right',
        sortValue: (r) => r.packaging_costs,
        render: (r) => formatINR(r.packaging_costs),
      },
      {
        key: 'night_store_costs',
        header: 'Night Store Fixed',
        align: 'right',
        sortValue: (r) => r.night_store_costs,
        render: (r) => formatINR(r.night_store_costs),
      },
      {
        key: 'contribution_margin',
        header: 'Total CM',
        align: 'right',
        sortValue: (r) => r.contribution_margin,
        render: (r) => (
          <span className={`font-semibold ${r.contribution_margin < 0 ? 'text-[#B83225]' : 'text-[#16835D]'}`}>
            {formatSignedINR(r.contribution_margin, false)}
          </span>
        ),
      },
      {
        key: 'contribution_margin_per_order',
        header: 'CM / Order',
        align: 'right',
        sortValue: (r) => r.contribution_margin_per_order,
        render: (r) => (
          <span
            className={`inline-flex rounded px-1.5 py-0.5 font-semibold ${
              r.contribution_margin_per_order < 0
                ? 'bg-[#FCEAE7] text-[#922B21]'
                : 'bg-[#ECFDF5] text-[#16835D]'
            }`}
          >
            {formatSignedINR(r.contribution_margin_per_order, true)}
          </span>
        ),
      },
    ],
    [],
  );

  const storeColumns: ColumnDef<StoreNightSummaryItem>[] = useMemo(
    () => [
      {
        key: 'city',
        header: 'City',
        sortValue: (r) => r.city,
        render: (r) => <span className="font-semibold text-[#202124]">{r.city}</span>,
      },
      {
        key: 'stores_count',
        header: 'Night Stores',
        align: 'right',
        sortValue: (r) => r.stores_count,
        render: (r) => formatNumber(r.stores_count),
      },
      {
        key: 'store_nights',
        header: 'Eligible Store-Nights',
        align: 'right',
        sortValue: (r) => r.store_nights,
        render: (r) => formatNumber(r.store_nights),
      },
      {
        key: 'zero_order_nights',
        header: 'Zero-Order Store-Nights',
        align: 'right',
        sortValue: (r) => r.zero_order_nights,
        render: (r) => (
          <span className={r.zero_order_nights > 0 ? 'font-semibold text-[#C78727]' : 'text-[#687078]'}>
            {formatNumber(r.zero_order_nights)}
          </span>
        ),
      },
      {
        key: 'total_night_orders',
        header: 'Night Orders',
        align: 'right',
        sortValue: (r) => r.total_night_orders,
        render: (r) => formatNumber(r.total_night_orders),
      },
      {
        key: 'avg_orders_per_store_night',
        header: 'Orders / Store-Night',
        align: 'right',
        sortValue: (r) => r.avg_orders_per_store_night,
        render: (r) => r.avg_orders_per_store_night.toFixed(2),
      },
      {
        key: 'total_fixed_cost',
        header: 'Fixed Store Cost (₹2,300/night)',
        align: 'right',
        sortValue: (r) => r.total_fixed_cost,
        render: (r) => formatINR(r.total_fixed_cost),
      },
      {
        key: 'fixed_cost_per_order',
        header: 'Fixed Cost / Order',
        align: 'right',
        sortValue: (r) => r.fixed_cost_per_order,
        render: (r) => <span className="text-[#B83225] font-medium">{formatINR(r.fixed_cost_per_order, true)}</span>,
      },
    ],
    [],
  );

  if (ueQ.loading && !ueQ.data) {
    return <PageSkeleton cards={5} />;
  }
  if (ueQ.error || !ueQ.data) {
    return <ErrorState message={ueQ.error ?? 'Failed to load unit economics'} onRetry={ueQ.refetch} />;
  }

  const ue = ueQ.data;
  const activeFocus = nightRow ?? dayRow;
  const totalStoreNights = ue.store_nights_summary.reduce((s, x) => s + x.store_nights, 0);
  const totalZeroOrderNights = ue.store_nights_summary.reduce((s, x) => s + x.zero_order_nights, 0);

  return (
    <div className="space-y-6">
      {/* Reconciliation & Formula Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E7E2DC] bg-white px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          {ue.reconciliation.reconciled ? (
            <Badge tone="positive">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Store-Night Cost Reconciled ({formatINR(ue.reconciliation.applicable_store_night_cost)})
            </Badge>
          ) : (
            <Badge tone="warning">
              <AlertTriangle className="h-3.5 w-3.5" />
              Filtered Scope Store-Cost Notice
            </Badge>
          )}
          <span className="text-[#687078]">
            Net Revenue = 22% × (GMV - Discount) + Delivery Fee · Night Store Cost = ₹2,300/night across all{' '}
            {formatNumber(totalStoreNights)} eligible store-nights ({formatNumber(totalZeroOrderNights)} with 0 orders).
          </span>
        </div>
        <span className="text-[#687078]">{periodSummaryLabel}</span>
      </div>

      {/* KPI Summary Cards */}
      {activeFocus && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <KpiCard
            staggerIndex={0}
            label={`${activeFocus.segment} Net Revenue`}
            value={formatINRCompact(activeFocus.net_revenue)}
            comparison={`GMV: ${formatINR(activeFocus.gmv)}`}
            description={`Goods 22% + Fees ${formatINRCompact(activeFocus.delivery_fee_revenue)}`}
            icon={<IndianRupee className="h-4 w-4" />}
          />
          <KpiCard
            staggerIndex={1}
            label={`${activeFocus.segment} Rider Cost / Ord`}
            value={formatINR(activeFocus.rider_cost_per_order, true)}
            comparison={`Total: ${formatINR(activeFocus.rider_costs)}`}
            description={`Packaging: ${formatINR(activeFocus.packaging_cost_per_order, true)}/order`}
            icon={<Truck className="h-4 w-4" />}
          />
          <KpiCard
            staggerIndex={2}
            label={`${activeFocus.segment} Discount Rate`}
            value={formatPercent(activeFocus.discount_pct_of_gmv)}
            comparison={`Discounts: ${formatINR(activeFocus.discounts)}`}
            description={`Goods Profit: ${formatINR(activeFocus.gross_profit)}`}
            icon={<Package className="h-4 w-4" />}
          />
          <KpiCard
            staggerIndex={3}
            label="Night Fixed Store Costs"
            value={formatINR(ue.reconciliation.applicable_store_night_cost)}
            comparison={`${formatNumber(totalZeroOrderNights)} zero-order store-nights`}
            description="Day segment receives ₹0 night store cost"
            tone="warning"
            icon={<Store className="h-4 w-4" />}
          />
          <KpiCard
            staggerIndex={4}
            label={`${activeFocus.segment} CM / Order`}
            value={formatSignedINR(activeFocus.contribution_margin_per_order, true)}
            comparison={`Total CM: ${formatINR(activeFocus.contribution_margin)}`}
            description={
              dayRow && nightRow
                ? `Day CM/ord: ${formatSignedINR(dayRow.contribution_margin_per_order, true)}`
                : 'Fully loaded segment margin'
            }
            tone={activeFocus.contribution_margin_per_order < 0 ? 'negative' : 'positive'}
          />
        </div>
      )}

      {/* A. Financial Waterfall + E. Per-Order Cost Composition */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card
          title="Contribution Margin Financial Waterfall"
          subtitle="Bridge from 22% Merchandise Gross Margin to final Contribution Margin (INR)"
          className="lg:col-span-2"
          action={
            <div className="inline-flex rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-0.5 text-xs">
              {(['Night', 'Day'] as const).map((seg) => (
                <button
                  key={seg}
                  type="button"
                  onClick={() => setWaterfallSegment(seg)}
                  className={`rounded px-3 py-1 font-medium transition-colors ${
                    waterfallSegment === seg
                      ? 'bg-[#E34234] text-white'
                      : 'text-[#687078] hover:text-[#202124]'
                  }`}
                >
                  {seg} P&amp;L
                </button>
              ))}
            </div>
          }
        >
          {activeWaterfallRow ? (
            <>
              <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-[#687078]">
                <span>
                  Delivered Orders: <strong className="text-[#202124]">{formatNumber(activeWaterfallRow.delivered_orders)}</strong>
                </span>
                <span>·</span>
                <span>
                  Gross GMV: <strong className="text-[#202124]">{formatINR(activeWaterfallRow.gmv)}</strong>
                </span>
                <span>·</span>
                <span>
                  Contribution Margin:{' '}
                  <strong
                    className={
                      activeWaterfallRow.contribution_margin < 0 ? 'text-[#B83225]' : 'text-[#16835D]'
                    }
                  >
                    {formatSignedINR(activeWaterfallRow.contribution_margin, false)} (
                    {formatSignedINR(activeWaterfallRow.contribution_margin_per_order, true)}/order)
                  </strong>
                </span>
              </div>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={waterfallData} margin={{ top: 10, right: 16, left: 20, bottom: 20 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="step"
                      stroke={CHART_COLORS.axis}
                      fontSize={10}
                      interval={0}
                      angle={-15}
                      textAnchor="end"
                      height={54}
                    />
                    <YAxis
                      stroke={CHART_COLORS.axis}
                      fontSize={11}
                      tickFormatter={(v) => `₹${(Number(v) / 1e5).toFixed(0)}L`}
                    />
                    <ReferenceLine y={0} stroke="#D5CFC7" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: CHART_COLORS.tooltipBg,
                        borderColor: CHART_COLORS.tooltipBorder,
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      formatter={(_value, _name, props) => {
                        const payload = (props as { payload?: WaterfallBar } | undefined)?.payload;
                        return [formatSignedINR(payload?.actualValue ?? 0, false), payload?.step ?? ''];
                      }}
                    />
                    <Bar dataKey="range" radius={[4, 4, 4, 4]} maxBarSize={48} {...getChartAnimationProps()}>
                      {waterfallData.map((entry) => (
                        <Cell key={entry.step} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </>
          ) : null}
        </Card>

        <Card
          title="Per-Order Cost Composition"
          subtitle="Variable rider & packaging costs vs allocated night store cost per order"
        >
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costCompositionData} margin={{ top: 12, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="segment" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v, name) => [
                    formatINR(toScalarNumber(v), true),
                    String(name ?? ''),
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="rider_per_order" name="Rider Cost / Ord" stackId="cost" fill={CHART_COLORS.accent} maxBarSize={68} {...getChartAnimationProps()} />
                <Bar dataKey="packaging_per_order" name="Packaging / Ord" stackId="cost" fill={CHART_COLORS.warning} maxBarSize={68} {...getChartAnimationProps()} />
                <Bar dataKey="store_per_order" name="Store Fixed / Ord" stackId="cost" fill={CHART_COLORS.negative} radius={[4, 4, 0, 0]} maxBarSize={68} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* B & C */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="City-Level Contribution Margin (Night & Day)"
          subtitle="Total INR Contribution Margin across segments"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ue.by_city} margin={{ top: 10, right: 16, left: 10, bottom: 18 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="segment" stroke={CHART_COLORS.axis} fontSize={10} angle={-15} textAnchor="end" height={48} />
                <YAxis
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${(Number(v) / 1e5).toFixed(0)}L`}
                />
                <ReferenceLine y={0} stroke="#475569" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatSignedINR(toScalarNumber(v), false), 'Total CM']}
                />
                <Bar dataKey="contribution_margin" radius={[4, 4, 0, 0]} {...getChartAnimationProps()}>
                  {ue.by_city.map((c) => (
                    <Cell
                      key={c.segment}
                      fill={c.contribution_margin >= 0 ? CHART_COLORS.positive : CHART_COLORS.negative}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Hour-Band Contribution Margin / Order"
          subtitle="Unit margin progression across the 6 IST hour bands"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ue.by_hour_band} margin={{ top: 10, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="segment" stroke={CHART_COLORS.axis} fontSize={10} angle={-15} textAnchor="end" height={48} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke="#475569" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatSignedINR(toScalarNumber(v), true), 'CM / Order']}
                />
                <Bar dataKey="contribution_margin_per_order" radius={[4, 4, 0, 0]} {...getChartAnimationProps()}>
                  {ue.by_hour_band.map((hb) => (
                    <Cell
                      key={hb.segment}
                      fill={hb.contribution_margin_per_order >= 0 ? CHART_COLORS.positive : CHART_COLORS.negative}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* D. Store-Night Cost & Zero-Order Nights Analysis */}
      <Card
        title="Night Store Fixed Cost & Zero-Order Night Coverage"
        subtitle="₹2,300 fixed store-night charge applied to every eligible post-launch store-night, including empty nights"
      >
        <DataTable
          rows={ue.store_nights_summary}
          columns={storeColumns}
          rowKey={(r) => r.city}
        />
      </Card>

      {/* Complete Financial Breakdown Table */}
      <Card
        title="Detailed Financial P&L Breakdown"
        subtitle="Complete INR ledger by city, day/night segment, and hour band"
        action={
          <div className="inline-flex rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-0.5 text-xs">
            {(
              [
                { id: 'by_city', label: 'By City & Day/Night' },
                { id: 'day_vs_night', label: 'Night vs Day' },
                { id: 'by_hour_band', label: 'By Hour Band' },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTableTab(t.id)}
                className={`rounded px-3 py-1 font-medium transition-colors ${
                  tableTab === t.id ? 'bg-[#E34234] text-white' : 'text-[#687078] hover:text-[#202124]'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        }
      >
        <DataTable
          rows={ue[tableTab]}
          columns={econColumns}
          rowKey={(r) => r.segment}
        />
      </Card>
    </div>
  );
}
