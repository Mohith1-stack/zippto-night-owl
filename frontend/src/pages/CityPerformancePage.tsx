import { useCallback, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Building2, IndianRupee, Moon, ShoppingBag, TrendingDown, X } from 'lucide-react';
import { getChartAnimationProps } from '../animations/animationUtils';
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
import { fetchCities, fetchCityDetail } from '../services/api';
import type { CanonicalCity, CityDetailResponse, CityMetricItem } from '../types/analytics';

const CITY_PALETTE: Record<string, string> = {
  Bengaluru: '#E34234',
  Mumbai: '#4775A8',
  Gurugram: '#16835D',
  Hyderabad: '#C78727',
};

export default function CityPerformancePage() {
  const { filters, periodSummaryLabel } = useFilters();
  const [pickedCity, setPickedCity] = useState<string>('Bengaluru');
  const selectedCity = filters.city || pickedCity;

  const citiesFetcher = useCallback((s: AbortSignal) => fetchCities(filters, s), [filters]);
  const citiesQ = useApiQuery(citiesFetcher);

  // Fetch all 4 cities' hourly detail so we can plot true 4-city hourly demand comparison
  const allHourlyFetcher = useCallback(
    async (s: AbortSignal) => {
      const names: CanonicalCity[] = ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'];
      const results = await Promise.all(names.map((c) => fetchCityDetail(c, filters, s)));
      return results;
    },
    [filters],
  );
  const allHourlyQ = useApiQuery(allHourlyFetcher);

  const detailFetcher = useCallback(
    (s: AbortSignal) => fetchCityDetail(selectedCity, filters, s),
    [selectedCity, filters],
  );
  const existingDetail = useMemo(
    () => (allHourlyQ.data ?? []).find((d) => d.city === selectedCity) ?? null,
    [allHourlyQ.data, selectedCity],
  );
  const detailQ = useApiQuery(detailFetcher, Boolean(selectedCity) && !existingDetail && !allHourlyQ.loading);
  const activeDetailData = existingDetail ?? detailQ.data;

  const visibleCities = useMemo(() => {
    const rows = citiesQ.data ?? [];
    if (filters.city) {
      return rows.filter((r) => r.city === filters.city);
    }
    return rows;
  }, [citiesQ.data, filters.city]);

  const summaryTotals = useMemo(() => {
    const rows = visibleCities;
    const totalOrders = rows.reduce((s, r) => s + r.delivered_orders, 0);
    const totalNetGmv = rows.reduce((s, r) => s + r.net_gmv, 0);
    const totalGrossGmv = rows.reduce((s, r) => s + r.gross_gmv, 0);
    const totalNightOrders = rows.reduce((s, r) => s + r.night_orders, 0);
    const totalNightCm = rows.reduce((s, r) => s + r.night_contribution_margin, 0);
    return {
      totalOrders,
      totalNetGmv,
      aov: totalOrders ? totalGrossGmv / totalOrders : 0,
      totalNightCm,
      nightCmPerOrder: totalNightOrders ? totalNightCm / totalNightOrders : 0,
    };
  }, [visibleCities]);

  const mergedHourlyDemand = useMemo(() => {
    const details: CityDetailResponse[] = allHourlyQ.data ?? [];
    if (details.length === 0) return [];
    const byHour: Record<number, Record<string, number | string>> = {};
    for (let h = 0; h < 24; h += 1) {
      byHour[h] = { hour_label: `${String(h).padStart(2, '0')}:00` };
    }
    for (const d of details) {
      for (const row of d.by_hour) {
        if (byHour[row.hour_key]) {
          byHour[row.hour_key][d.city] = row.delivered_orders;
        }
      }
    }
    return Object.values(byHour);
  }, [allHourlyQ.data]);

  const tableColumns: ColumnDef<CityMetricItem>[] = useMemo(
    () => [
      {
        key: 'city',
        header: 'City',
        sortValue: (r) => r.city,
        render: (r) => (
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: CITY_PALETTE[r.city] ?? CHART_COLORS.accent }}
            />
            <span className="font-semibold text-[#202124]">{r.city}</span>
            <Badge tone="neutral">#{r.rank_by_net_gmv}</Badge>
          </div>
        ),
      },
      {
        key: 'delivered_orders',
        header: 'Delivered Orders',
        align: 'right',
        sortValue: (r) => r.delivered_orders,
        render: (r) => formatNumber(r.delivered_orders),
      },
      {
        key: 'net_gmv',
        header: 'Net GMV',
        align: 'right',
        sortValue: (r) => r.net_gmv,
        render: (r) => <span className="font-medium text-[#202124]">{formatINR(r.net_gmv)}</span>,
      },
      {
        key: 'night_orders',
        header: 'Night Orders',
        align: 'right',
        sortValue: (r) => r.night_orders,
        render: (r) => formatNumber(r.night_orders),
      },
      {
        key: 'night_aov',
        header: 'Night AOV',
        align: 'right',
        sortValue: (r) => r.night_aov,
        render: (r) => formatINR(r.night_aov, true),
      },
      {
        key: 'night_contribution_margin',
        header: 'Night Contribution',
        align: 'right',
        sortValue: (r) => r.night_contribution_margin,
        render: (r) => (
          <span
            className={`font-semibold ${
              r.night_contribution_margin < 0 ? 'text-[#B83225]' : 'text-[#16835D]'
            }`}
          >
            {formatSignedINR(r.night_contribution_margin, false)}
          </span>
        ),
      },
      {
        key: 'night_cm_per_order',
        header: 'Night CM / Order',
        align: 'right',
        sortValue: (r) => r.night_cm_per_order,
        render: (r) => (
          <span
            className={`inline-flex rounded px-1.5 py-0.5 font-semibold ${
              r.night_cm_per_order < 0
                ? 'bg-[#FCEAE7] text-[#922B21]'
                : 'bg-[#ECFDF5] text-[#16835D]'
            }`}
          >
            {formatSignedINR(r.night_cm_per_order, true)}
          </span>
        ),
      },
      {
        key: 'refund_rate_pct',
        header: 'Refund Rate',
        align: 'right',
        sortValue: (r) => r.refund_rate_pct,
        render: (r) => formatPercent(r.refund_rate_pct),
      },
      {
        key: 'on_time_pct',
        header: 'On-Time %',
        align: 'right',
        sortValue: (r) => r.on_time_pct,
        render: (r) => formatPercent(r.on_time_pct),
      },
    ],
    [],
  );

  if (citiesQ.loading && !citiesQ.data) {
    return <PageSkeleton cards={5} />;
  }
  if (citiesQ.error || !citiesQ.data) {
    return <ErrorState message={citiesQ.error ?? 'Failed to load cities'} onRetry={citiesQ.refetch} />;
  }

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard
          staggerIndex={0}
          label="Delivered Orders"
          value={formatNumber(summaryTotals.totalOrders)}
          description={filters.city ? `${filters.city} scope` : 'All 4 cities'}
          period={periodSummaryLabel}
          icon={<ShoppingBag className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={1}
          label="Net GMV"
          value={formatINRCompact(summaryTotals.totalNetGmv)}
          description={formatINR(summaryTotals.totalNetGmv)}
          icon={<IndianRupee className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={2}
          label="Blended AOV"
          value={formatINR(summaryTotals.aov, true)}
          description="Gross GMV / Delivered orders"
          icon={<Building2 className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={3}
          label="Night Contribution"
          value={formatINRCompact(summaryTotals.totalNightCm)}
          description={formatINR(summaryTotals.totalNightCm)}
          tone={summaryTotals.totalNightCm < 0 ? 'negative' : 'positive'}
          icon={<Moon className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={4}
          label="Night CM / Order"
          value={formatSignedINR(summaryTotals.nightCmPerOrder, true)}
          description="Includes eligible store-nights"
          tone={summaryTotals.nightCmPerOrder < 0 ? 'negative' : 'positive'}
          icon={<TrendingDown className="h-4 w-4" />}
        />
      </div>

      {/* 6 Visualizations Grid */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Net GMV by City" subtitle="Delivered GMV net of linked refunds (INR)">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={visibleCities} margin={{ top: 10, right: 16, left: 10, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis
                  stroke={CHART_COLORS.axis}
                  fontSize={11}
                  tickFormatter={(v) => `₹${(Number(v) / 1e7).toFixed(1)}Cr`}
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
                <Bar dataKey="net_gmv" radius={[6, 6, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {visibleCities.map((c) => (
                    <Cell key={c.city} fill={CITY_PALETTE[c.city] ?? CHART_COLORS.accent} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Night Contribution Margin per Order" subtitle="Includes ₹2,300 fixed cost per store-night">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={visibleCities} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke="#D5CFC7" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatSignedINR(toScalarNumber(v), true), 'Night CM / Order']}
                />
                <Bar dataKey="night_cm_per_order" radius={[6, 6, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {visibleCities.map((c) => (
                    <Cell
                      key={c.city}
                      fill={c.night_cm_per_order >= 0 ? CHART_COLORS.positive : CHART_COLORS.negative}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Day vs Night Contribution Margin / Order" subtitle="Comparing daytime profitability against midnight-to-4 AM">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={visibleCities} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke="#D5CFC7" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v, name) => [
                    formatSignedINR(toScalarNumber(v), true),
                    String(name ?? ''),
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="day_cm_per_order" name="Day CM / Order" fill={CHART_COLORS.positive} radius={[4, 4, 0, 0]} maxBarSize={36} {...getChartAnimationProps()} />
                <Bar dataKey="night_cm_per_order" name="Night CM / Order" fill={CHART_COLORS.negative} radius={[4, 4, 0, 0]} maxBarSize={36} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Hourly Order Demand by City (IST)" subtitle="24-hour order profile across all 4 cities">
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={mergedHourlyDemand} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="hour_label" stroke={CHART_COLORS.axis} fontSize={11} minTickGap={16} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                {(filters.city ? [filters.city] : ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']).map(
                  (c) => (
                    <Line
                      key={c}
                      type="monotone"
                      dataKey={c}
                      stroke={CITY_PALETTE[c] ?? CHART_COLORS.accent}
                      strokeWidth={2}
                      dot={false}
                      {...getChartAnimationProps()}
                    />
                  ),
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Refund Rate by City (%)" subtitle="Absolute linked refunded GMV as % of delivered GMV">
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={visibleCities} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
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
                <Bar dataKey="refund_rate_pct" fill={CHART_COLORS.warning} radius={[5, 5, 0, 0]} maxBarSize={48} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="On-Time Delivery by City (%)" subtitle="Delivered within promised minutes">
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={visibleCities} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="city" stroke={CHART_COLORS.axis} fontSize={12} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: CHART_COLORS.tooltipBg,
                    borderColor: CHART_COLORS.tooltipBorder,
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(v) => [formatPercent(toScalarNumber(v)), 'On-Time %']}
                />
                <Bar dataKey="on_time_pct" fill={CHART_COLORS.cyan} radius={[5, 5, 0, 0]} maxBarSize={48} {...getChartAnimationProps()} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Interactive Comparison Table */}
      <RevealSection>
      <Card
        title="City Performance Comparison"
        subtitle="Click any city row to inspect its hourly metrics and weekly order trend below"
      >
        <DataTable
          rows={visibleCities}
          columns={tableColumns}
          rowKey={(r) => r.city}
          selectedKey={selectedCity}
          onRowClick={(r) => setPickedCity(r.city)}
        />
      </Card>
      </RevealSection>

      {/* City Drill-Down Detail View */}
      {selectedCity && (
        <Card
          title={`City Detail View — ${selectedCity}`}
          subtitle="Hourly contribution margin, order volume, and weekly trend for the selected city"
          elevated
          action={
            <button
              type="button"
              onClick={() => setPickedCity('')}
              className="inline-flex items-center gap-1 rounded-md border border-[#E7E2DC] bg-white px-2.5 py-1 text-xs text-[#202124] hover:border-[#E34234] hover:text-[#E34234]"
            >
              <X className="h-3.5 w-3.5" />
              Close Detail
            </button>
          }
        >
          {!activeDetailData && (allHourlyQ.loading || detailQ.loading) ? (
            <div className="py-8 text-center text-xs text-[#687078]">
              Loading {selectedCity} hourly and weekly drill-down...
            </div>
          ) : detailQ.error && !activeDetailData ? (
            <ErrorState message={detailQ.error} onRetry={detailQ.refetch} />
          ) : activeDetailData ? (
            <div className={`grid grid-cols-1 gap-5 lg:grid-cols-2 ${MOTION_VARIANTS.emptyState}`}>
              <div className="rounded-lg border border-[#E7E2DC] bg-white p-4">
                <h3 className="mb-3 text-xs font-semibold text-[#202124] uppercase">
                  {selectedCity} — Hourly Contribution Margin / Order (IST)
                </h3>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={activeDetailData.by_hour}>
                      <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="hour_key" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(h) => `${h}h`} />
                      <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                      <ReferenceLine y={0} stroke="#D5CFC7" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: CHART_COLORS.tooltipBg,
                          borderColor: CHART_COLORS.tooltipBorder,
                          borderRadius: 8,
                          fontSize: 12,
                        }}
                        formatter={(v) => [formatSignedINR(toScalarNumber(v), true), 'CM / Order']}
                      />
                      <Bar dataKey="cm_per_order" radius={[3, 3, 0, 0]} {...getChartAnimationProps()}>
                        {activeDetailData.by_hour.map((h) => (
                          <Cell
                            key={h.hour_key}
                            fill={
                              h.day_part === 'Night'
                                ? h.cm_per_order < 0
                                  ? CHART_COLORS.negative
                                  : CHART_COLORS.accent
                                : CHART_COLORS.positive
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-lg border border-[#E7E2DC] bg-white p-4">
                <h3 className="mb-3 text-xs font-semibold text-[#202124] uppercase">
                  {selectedCity} — Weekly Night vs Total Orders
                </h3>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={activeDetailData.weekly}>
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
                      <Line type="monotone" dataKey="total_orders" name="Total Orders" stroke={CHART_COLORS.cyan} strokeWidth={2} {...getChartAnimationProps()} />
                      <Line type="monotone" dataKey="night_orders" name="Night Orders" stroke={CHART_COLORS.accent} strokeWidth={2} {...getChartAnimationProps()} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          ) : null}
        </Card>
      )}
    </div>
  );
}
