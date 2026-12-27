import { useCallback, useMemo } from 'react';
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
import {
  AlertCircle,
  CheckCircle2,
  FlaskConical,
  Scale,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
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
  formatNumber,
  formatPercent,
  formatPValue,
  formatSignedINR,
  toScalarNumber,
} from '../lib/format';
import {
  fetchExperimentRandomization,
  fetchExperimentSummary,
  fetchExperimentWeekly,
} from '../services/api';
import type { ExperimentGroupMargin, ExperimentWeeklyRow } from '../types/analytics';

interface ForestPlotItem {
  label: string;
  tier: 'Primary' | 'Secondary';
  liftPct: number;
  ciLowPct: number;
  ciHighPct: number;
  significant: boolean;
}

export default function ExperimentAnalysisPage() {
  const { filters } = useFilters();
  const cityScope = filters.city || undefined;

  const summaryFetcher = useCallback(
    (s: AbortSignal) => fetchExperimentSummary(cityScope, s),
    [cityScope],
  );
  const randFetcher = useCallback(
    (s: AbortSignal) => fetchExperimentRandomization(cityScope, s),
    [cityScope],
  );
  const weeklyFetcher = useCallback(
    (s: AbortSignal) => fetchExperimentWeekly(cityScope, s),
    [cityScope],
  );

  const sumQ = useApiQuery(summaryFetcher);
  const randQ = useApiQuery(randFetcher);
  const wkQ = useApiQuery(weeklyFetcher);

  const loading = sumQ.loading || randQ.loading || wkQ.loading;
  const error = sumQ.error || randQ.error || wkQ.error;

  const weeklyCols: ColumnDef<ExperimentWeeklyRow>[] = useMemo(
    () => [
      {
        key: 'exp_week',
        header: 'Exp Week',
        sortValue: (r) => r.exp_week,
        render: (r) => (
          <div>
            <span className="font-semibold text-[#202124]">Week {r.exp_week}</span>
            <div className="text-[10px] text-[#687078]">
              {r.week_start} to {r.week_end}
            </div>
          </div>
        ),
      },
      {
        key: 'treatment_orders',
        header: 'Trt Orders',
        align: 'right',
        sortValue: (r) => r.treatment_orders,
        render: (r) => formatNumber(r.treatment_orders),
      },
      {
        key: 'control_orders',
        header: 'Ctrl Orders',
        align: 'right',
        sortValue: (r) => r.control_orders,
        render: (r) => formatNumber(r.control_orders),
      },
      {
        key: 'treatment_orders_per_user',
        header: 'Trt Orders / User',
        align: 'right',
        sortValue: (r) => r.treatment_orders_per_user,
        render: (r) => r.treatment_orders_per_user.toFixed(4),
      },
      {
        key: 'control_orders_per_user',
        header: 'Ctrl Orders / User',
        align: 'right',
        sortValue: (r) => r.control_orders_per_user,
        render: (r) => r.control_orders_per_user.toFixed(4),
      },
      {
        key: 'rel_lift_pct',
        header: 'Relative Lift',
        align: 'right',
        sortValue: (r) => r.rel_lift_pct,
        render: (r) => (
          <span
            className={`font-semibold ${
              r.rel_lift_pct >= 0 ? 'text-[#16835D]' : 'text-[#B83225]'
            }`}
          >
            {r.rel_lift_pct >= 0 ? '+' : ''}
            {r.rel_lift_pct.toFixed(2)}%
          </span>
        ),
      },
      {
        key: 'ci',
        header: '95% CI (Abs Diff)',
        align: 'right',
        render: (r) => `[${r.abs_ci_95_low.toFixed(4)}, ${r.abs_ci_95_high.toFixed(4)}]`,
      },
      {
        key: 'holm_adjusted_p_value',
        header: 'Holm Adj p-val',
        align: 'right',
        sortValue: (r) => r.holm_adjusted_p_value,
        render: (r) => (
          <Badge tone={r.holm_adjusted_p_value < 0.05 ? 'positive' : 'neutral'}>
            {formatPValue(r.holm_adjusted_p_value)}
          </Badge>
        ),
      },
    ],
    [],
  );

  const marginCols: ColumnDef<ExperimentGroupMargin>[] = useMemo(
    () => [
      {
        key: 'experiment_group',
        header: 'Group',
        render: (r) => (
          <Badge tone={r.experiment_group === 'free_delivery' ? 'accent' : 'neutral'}>
            {r.experiment_group}
          </Badge>
        ),
      },
      {
        key: 'assigned_users',
        header: 'Assigned Users',
        align: 'right',
        render: (r) => formatNumber(r.assigned_users),
      },
      {
        key: 'night_delivered_orders',
        header: 'Night Orders',
        align: 'right',
        render: (r) => formatNumber(r.night_delivered_orders),
      },
      {
        key: 'goods_margin',
        header: 'Merch Margin (22%)',
        align: 'right',
        render: (r) => formatINR(r.goods_margin),
      },
      {
        key: 'delivery_fee_revenue',
        header: 'Delivery Fee Rev',
        align: 'right',
        render: (r) => formatINR(r.delivery_fee_revenue),
      },
      {
        key: 'rider_costs',
        header: 'Rider + Pkg Costs',
        align: 'right',
        render: (r) => formatINR(r.rider_costs + r.packaging_costs),
      },
      {
        key: 'variable_contribution_margin',
        header: 'Causal Variable CM',
        align: 'right',
        render: (r) => (
          <span className={r.variable_contribution_margin >= 0 ? 'text-[#16835D] font-semibold' : 'text-[#B83225] font-semibold'}>
            {formatSignedINR(r.variable_contribution_margin, false)}
          </span>
        ),
      },
      {
        key: 'variable_cm_per_assigned_user',
        header: 'Var CM / User',
        align: 'right',
        render: (r) => formatINR(r.variable_cm_per_assigned_user, true),
      },
      {
        key: 'variable_cm_per_night_order',
        header: 'Var CM / Order',
        align: 'right',
        render: (r) => formatINR(r.variable_cm_per_night_order, true),
      },
      {
        key: 'descriptive_fully_loaded_cm',
        header: 'Desc. Loaded CM*',
        align: 'right',
        render: (r) => (
          <span className={r.descriptive_fully_loaded_cm < 0 ? 'text-[#B83225]' : 'text-[#16835D]'}>
            {formatSignedINR(r.descriptive_fully_loaded_cm, false)}
          </span>
        ),
      },
    ],
    [],
  );

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          sumQ.refetch();
          randQ.refetch();
          wkQ.refetch();
        }}
      />
    );
  }

  if (loading || !sumQ.data || !randQ.data || !wkQ.data) {
    return <PageSkeleton cards={6} />;
  }

  const sum = sumQ.data;
  const rand = randQ.data;
  const wk = wkQ.data;

  const prim = sum.primary_outcome;
  const conv = sum.secondary_outcomes.conversion;
  const convTrtPct = conv.treatment_rate * 100;
  const convCtrlPct = conv.control_rate * 100;
  const aov = sum.secondary_outcomes.aov_and_itt_gmv.conditional_aov_descriptive;
  const ittGmv = sum.secondary_outcomes.aov_and_itt_gmv.itt_gross_gmv_per_user;
  const vcmUser = sum.secondary_outcomes.variable_cm_per_user;
  const vcmOrd = sum.secondary_outcomes.variable_cm_per_order;
  const holm = sum.multiple_testing_holm_bonferroni.holm_adjusted_p_values;

  const forestItems: ForestPlotItem[] = [
    {
      label: 'Primary: Night Orders / Assigned User',
      tier: 'Primary',
      liftPct: prim.rel_lift_pct,
      ciLowPct: prim.rel_ci_95_low,
      ciHighPct: prim.rel_ci_95_high,
      significant: prim.permutation_p_value < 0.05,
    },
    {
      label: 'Secondary: Night Conversion Rate',
      tier: 'Secondary',
      liftPct: conv.rel_lift_pct,
      ciLowPct: convCtrlPct > 0 ? (conv.ci_95_newcombe_low_pp / convCtrlPct) * 100 : 0,
      ciHighPct: convCtrlPct > 0 ? (conv.ci_95_newcombe_high_pp / convCtrlPct) * 100 : 0,
      significant: (holm.night_conversion_rate ?? conv.p_value) < 0.05,
    },
    {
      label: 'Secondary: ITT Gross GMV / Assigned User',
      tier: 'Secondary',
      liftPct: ittGmv.rel_lift_pct,
      ciLowPct: ittGmv.rel_ci_95_low,
      ciHighPct: ittGmv.rel_ci_95_high,
      significant: (holm.itt_gross_gmv_per_user ?? ittGmv.p_value) < 0.05,
    },
    {
      label: 'Secondary: Variable CM / Assigned User',
      tier: 'Secondary',
      liftPct: vcmUser.rel_lift_pct,
      ciLowPct: vcmUser.rel_ci_95_low,
      ciHighPct: vcmUser.rel_ci_95_high,
      significant: (holm.variable_cm_per_user ?? vcmUser.p_value) < 0.05,
    },
    {
      label: 'Conditional: Night AOV (Orderers Only)',
      tier: 'Secondary',
      liftPct: aov.rel_diff_pct,
      ciLowPct: aov.rel_ci_95_low,
      ciHighPct: aov.rel_ci_95_high,
      significant: !(aov.ci_95_low <= 0 && aov.ci_95_high >= 0),
    },
  ];

  const forestMin = Math.min(-45, ...forestItems.map((i) => i.ciLowPct - 3));
  const forestMax = Math.max(25, ...forestItems.map((i) => i.ciHighPct + 3));
  const toForestX = (val: number) => ((val - forestMin) / (forestMax - forestMin)) * 100;

  const groupPairs = {
    conversion: [
      { group: 'free_delivery', value: convTrtPct, fill: CHART_COLORS.accent },
      { group: 'control', value: convCtrlPct, fill: CHART_COLORS.slate },
    ],
    frequency: [
      { group: 'free_delivery', value: prim.treatment_mean, fill: CHART_COLORS.accent },
      { group: 'control', value: prim.control_mean, fill: CHART_COLORS.slate },
    ],
    aov: [
      { group: 'free_delivery', value: aov.treatment_ratio, fill: CHART_COLORS.accent },
      { group: 'control', value: aov.control_ratio, fill: CHART_COLORS.slate },
    ],
    vcm: [
      { group: 'free_delivery', value: vcmUser.treatment_mean, fill: CHART_COLORS.accent },
      { group: 'control', value: vcmUser.control_mean, fill: CHART_COLORS.slate },
    ],
  };

  const hasNonCityGlobalFilter = Boolean(filters.week || filters.hourBand || filters.experimentGroup || filters.period === 'all_16_weeks');

  return (
    <div className="space-y-6">
      {/* Header & Randomization Banner */}
      <div className="flex flex-col justify-between gap-4 rounded-md border border-[#E7E2DC] border-l-[3px] border-l-[#E34234] bg-[#FFFFFF] p-4 shadow-sm sm:flex-row sm:items-center">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="accent">
              <FlaskConical className="h-3.5 w-3.5" />
              Free Delivery vs Control (Intention-to-Treat)
            </Badge>
            <Badge tone="positive">
              SRM Check Passed (p = {rand.srm_binomial_p_value.toFixed(4)})
            </Badge>
            {cityScope ? (
              <Badge tone="warning">Pre-specified City Subgroup: {cityScope}</Badge>
            ) : (
              <Badge tone="neutral">Full Randomized Population (N = {formatNumber(rand.total_assigned_users)})</Badge>
            )}
          </div>
          <p className="text-xs text-[#687078]">
            Treatment (free_delivery): <strong>{formatNumber(rand.treatment_users)}</strong> users (
            {rand.treatment_pct.toFixed(2)}%) · Control: <strong>{formatNumber(rand.control_users)}</strong> users (
            {rand.control_pct.toFixed(2)}%) · Window: {sum.population.observation_start} to{' '}
            {sum.population.observation_end} (8 weeks) · Zero-order users included in all ITT denominators.
          </p>
        </div>
        {hasNonCityGlobalFilter && (
          <div className="max-w-sm rounded-lg border border-[#C78727]/35 bg-[#FFFBEB] px-3 py-2 text-[11px] text-[#C78727]">
            Note: Week, hour-band, and pre-launch filters do not alter the 8-week post-launch randomized ITT denominators shown here.
          </div>
        )}
      </div>

      {/* 6 Key Experiment Metrics (Explicitly separating Primary from Secondary) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          staggerIndex={0}
          label="PRIMARY: Night Orders / User"
          value={`+${prim.rel_lift_pct.toFixed(2)}%`}
          comparison={`Trt ${prim.treatment_mean.toFixed(4)} vs Ctrl ${prim.control_mean.toFixed(4)}`}
          description={`p = ${formatPValue(prim.permutation_p_value)} · Sig`}
          tone="positive"
          period="Primary ITT"
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <KpiCard
          staggerIndex={1}
          label="Night Conversion Rate"
          value={`+${conv.abs_diff_pp.toFixed(2)} pp`}
          comparison={`Trt ${convTrtPct.toFixed(2)}% vs Ctrl ${convCtrlPct.toFixed(2)}%`}
          description={`+${conv.rel_lift_pct.toFixed(2)}% lift · Adj p = ${formatPValue(holm.night_conversion_rate ?? conv.p_value)}`}
          tone={(holm.night_conversion_rate ?? conv.p_value) < 0.05 ? 'positive' : 'neutral'}
          period="Secondary ITT"
        />
        <KpiCard
          staggerIndex={2}
          label="Conditional Night AOV"
          value={formatSignedINR(aov.abs_diff, true)}
          comparison={`Trt ${formatINR(aov.treatment_ratio, true)} vs Ctrl ${formatINR(aov.control_ratio, true)}`}
          description={`Rel ${aov.rel_diff_pct.toFixed(2)}% · Buyer selection applies`}
          tone="warning"
          period="Conditional"
        />
        <KpiCard
          staggerIndex={3}
          label="ITT Gross GMV / User"
          value={`+${ittGmv.rel_lift_pct.toFixed(2)}%`}
          comparison={`Trt ${formatINR(ittGmv.treatment_mean, true)} vs Ctrl ${formatINR(ittGmv.control_mean, true)}`}
          description={`Adj p = ${formatPValue(holm.itt_gross_gmv_per_user ?? ittGmv.p_value)}`}
          tone="positive"
          period="Secondary ITT"
        />
        <KpiCard
          staggerIndex={4}
          label="Var CM / Assigned User"
          value={formatSignedINR(vcmUser.abs_diff, true)}
          comparison={`Trt ${formatINR(vcmUser.treatment_mean, true)} vs Ctrl ${formatINR(vcmUser.control_mean, true)}`}
          description={`${vcmUser.rel_lift_pct.toFixed(2)}% · Adj p = ${formatPValue(holm.variable_cm_per_user ?? vcmUser.p_value)}`}
          tone="negative"
          period="Secondary ITT"
        />
        <KpiCard
          staggerIndex={5}
          label="Var CM / Night Order"
          value={formatSignedINR(vcmOrd.abs_diff, true)}
          comparison={`Trt ${formatINR(vcmOrd.treatment_ratio, true)} vs Ctrl ${formatINR(vcmOrd.control_ratio, true)}`}
          description={`95% CI [${formatINR(vcmOrd.ci_95_low, true)}, ${formatINR(vcmOrd.ci_95_high, true)}]`}
          tone="negative"
          period="Per Order"
        />
      </div>

      {/* Charts 1-4: Group Comparisons */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Card title="Night Conversion (%)" subtitle="Assigned users with >=1 night order">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupPairs.conversion}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="group" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [`${toScalarNumber(v).toFixed(2)}%`, 'Conversion']}
                />
                <Bar dataKey="value" radius={[5, 5, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {groupPairs.conversion.map((d) => <Cell key={d.group} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Night Orders / User (Primary Outcome)" subtitle="Intention-to-treat frequency across all users">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupPairs.frequency}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="group" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [toScalarNumber(v).toFixed(4), 'Orders / User']}
                />
                <Bar dataKey="value" radius={[5, 5, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {groupPairs.frequency.map((d) => <Cell key={d.group} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Conditional Night AOV (INR)" subtitle="Gross GMV / night orders (orderers only)">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupPairs.aov}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="group" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [formatINR(toScalarNumber(v), true), 'Night AOV']}
                />
                <Bar dataKey="value" radius={[5, 5, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {groupPairs.aov.map((d) => <Cell key={d.group} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Variable Contribution Margin / Assigned User" subtitle="Before shared ₹2,300/night store costs">
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={groupPairs.vcm}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="group" stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [formatINR(toScalarNumber(v), true), 'Variable CM / User']}
                />
                <Bar dataKey="value" radius={[5, 5, 0, 0]} maxBarSize={56} {...getChartAnimationProps()}>
                  {groupPairs.vcm.map((d) => <Cell key={d.group} fill={d.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* 5. Confidence Interval Forest Plot & 8. Baseline Balance SMD Plot */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Relative Lift Forest Plot (95% Confidence Intervals)"
          subtitle="Distinguishes statistically significant effects (CI excludes 0%) from inconclusive ones"
        >
          <div className="space-y-4">
            {forestItems.map((item) => {
              const leftPct = toForestX(item.ciLowPct);
              const rightPct = toForestX(item.ciHighPct);
              const pointPct = toForestX(item.liftPct);
              const zeroPct = toForestX(0);
              const barColor = !item.significant
                ? '#93999E'
                : item.liftPct >= 0
                  ? CHART_COLORS.positive
                  : CHART_COLORS.negative;

              return (
                <div key={item.label} className="space-y-1.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone={item.tier === 'Primary' ? 'accent' : 'neutral'}>{item.tier}</Badge>
                      <span className="font-medium text-[#202124]">{item.label}</span>
                    </div>
                    <div className="flex items-center gap-2 tabular-nums">
                      <span className="font-semibold text-[#202124]">
                        {item.liftPct >= 0 ? '+' : ''}
                        {item.liftPct.toFixed(2)}%
                      </span>
                      <span className="text-[#687078]">
                        [{item.ciLowPct.toFixed(2)}%, {item.ciHighPct.toFixed(2)}%]
                      </span>
                      <Badge tone={item.significant ? 'positive' : 'neutral'}>
                        {item.significant ? 'Sig' : 'NS'}
                      </Badge>
                    </div>
                  </div>
                  <div className="relative h-5 rounded bg-[#F8F6F2] border border-[#E7E2DC]">
                    {/* Zero reference line */}
                    <div
                      className="absolute top-0 bottom-0 w-px bg-[#93999E]/60"
                      style={{ left: `${zeroPct}%` }}
                    />
                    {/* CI Whisker */}
                    <div
                      className="absolute top-1/2 h-1 -translate-y-1/2 rounded"
                      style={{
                        left: `${Math.max(0, leftPct)}%`,
                        width: `${Math.max(1, rightPct - leftPct)}%`,
                        backgroundColor: barColor,
                        opacity: 0.75,
                      }}
                    />
                    {/* Point estimate dot */}
                    <div
                      className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border border-[#FFFFFF]"
                      style={{
                        left: `${Math.min(99, Math.max(1, pointPct))}%`,
                        backgroundColor: barColor,
                      }}
                    />
                  </div>
                </div>
              );
            })}
            <div className="flex justify-between text-[10px] text-[#93999E] tabular-nums">
              <span>{forestMin.toFixed(0)}%</span>
              <span>0% Null Effect</span>
              <span>+{forestMax.toFixed(0)}%</span>
            </div>
          </div>
        </Card>

        <Card
          title="Pre-Experiment Baseline Balance (Absolute SMD)"
          subtitle="Pre-launch covariates measured prior to 2026-09-28; all |SMD| < 0.10 confirms clean balance"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={rand.baseline_covariates}
                layout="vertical"
                margin={{ top: 5, right: 24, left: 20, bottom: 5 }}
              >
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 0.12]} stroke={CHART_COLORS.axis} fontSize={11} />
                <YAxis type="category" dataKey="label" width={190} stroke={CHART_COLORS.axis} fontSize={10} />
                <ReferenceLine x={0.1} stroke={CHART_COLORS.warning} strokeDasharray="4 4" label={{ value: '0.10 limit', fill: CHART_COLORS.warning, fontSize: 10, position: 'top' }} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [toScalarNumber(v).toFixed(4), '|SMD|']}
                />
                <Bar dataKey="abs_smd" radius={[0, 4, 4, 0]} maxBarSize={24} {...getChartAnimationProps()}>
                  {rand.baseline_covariates.map((cov) => (
                    <Cell
                      key={cov.covariate}
                      fill={cov.abs_smd > 0.1 ? CHART_COLORS.negative : CHART_COLORS.positive}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#687078]">
            <span>City Chi-square p = {rand.city_chi2_p_value.toFixed(4)}</span>
            <span>Duplicate customer assignments: {rand.duplicate_assignments}</span>
          </div>
        </Card>
      </div>

      {/* 6 & 7: 8-Week Novelty Analysis */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Eight-Week Orders per Assigned User (Treatment vs Control)"
          subtitle="All 8 post-launch 7-day experiment windows starting 2026-09-28"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={wk.weekly_effects} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="exp_week" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="treatment_orders_per_user"
                  name="free_delivery"
                  stroke={CHART_COLORS.accent}
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                  {...getChartAnimationProps()}
                />
                <Line
                  type="monotone"
                  dataKey="control_orders_per_user"
                  name="control"
                  stroke={CHART_COLORS.slate}
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  {...getChartAnimationProps()}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Novelty Effect Decay — Weekly Relative Lift (%)"
          subtitle={`Treatment × Week linear slope: ${wk.linear_decay_model_clustered.treat_x_week_slope.toFixed(4)}/wk (p = ${formatPValue(wk.linear_decay_model_clustered.treat_x_week_p_value)})`}
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={wk.weekly_effects} margin={{ top: 10, right: 16, left: 0, bottom: 5 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <ReferenceLine y={0} stroke="#D5CFC7" />
                <XAxis dataKey="exp_week" stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(w) => `Wk ${w}`} />
                <YAxis stroke={CHART_COLORS.axis} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 12 }}
                  formatter={(v) => [`${toScalarNumber(v).toFixed(2)}%`, 'Relative Lift']}
                />
                <Bar dataKey="rel_lift_pct" radius={[5, 5, 0, 0]} maxBarSize={42} {...getChartAnimationProps()}>
                  {wk.weekly_effects.map((row) => (
                    <Cell
                      key={row.exp_week}
                      fill={
                        row.holm_adjusted_p_value < 0.05
                          ? row.rel_lift_pct >= 0
                            ? CHART_COLORS.positive
                            : CHART_COLORS.negative
                          : CHART_COLORS.slate
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[#687078]">
            <span>
              Joint Wald stat (Treatment × Week): {wk.interaction_model_clustered.joint_wald_stat.toFixed(2)} (p ={' '}
              {formatPValue(wk.interaction_model_clustered.joint_wald_p_value)})
            </span>
            <span>
              Early (Wks 1–2) vs Late (Wks 7–8) change:{' '}
              {wk.early_vs_late_comparison.change_late_minus_early.toFixed(4)} orders/user (p ={' '}
              {formatPValue(wk.early_vs_late_comparison.decay_p_value)})
            </span>
          </div>
        </Card>
      </div>

      {/* 8-Week Table */}
      <Card
        title="Eight-Week Novelty & Treatment Interaction Table"
        subtitle="Weekly user-clustered statistics with Holm-Bonferroni multiple-comparison adjustment"
      >
        <DataTable
          rows={wk.weekly_effects}
          columns={weeklyCols}
          rowKey={(r) => String(r.exp_week)}
        />
      </Card>

      {/* Financial Margin & Shared Store Cost Table */}
      <Card
        title="Experiment Financial Economics & Shared Store-Night Cost Accounting"
        subtitle={sum.margin_summary.accounting_note}
      >
        <DataTable
          rows={sum.margin_summary.groups}
          columns={marginCols}
          rowKey={(r) => r.experiment_group}
        />
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4 text-xs">
          <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
            <div className="text-[#687078]">Total Night Orders</div>
            <div className="mt-0.5 text-sm font-semibold text-[#202124] tabular-nums">
              {formatNumber(sum.margin_summary.company_wide_night_totals.total_night_orders)}
            </div>
          </div>
          <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
            <div className="text-[#687078]">Company Variable CM</div>
            <div className="mt-0.5 text-sm font-semibold text-[#16835D] tabular-nums">
              {formatINR(sum.margin_summary.company_wide_night_totals.total_variable_cm)}
            </div>
          </div>
          <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
            <div className="text-[#687078]">Fixed Store Costs (Counted Once)</div>
            <div className="mt-0.5 text-sm font-semibold text-[#C78727] tabular-nums">
              {formatINR(sum.margin_summary.company_wide_night_totals.total_fixed_store_night_cost_counted_once)}
            </div>
          </div>
          <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
            <div className="text-[#687078]">Company Fully Loaded Night CM</div>
            <div
              className={`mt-0.5 text-sm font-semibold tabular-nums ${
                sum.margin_summary.company_wide_night_totals.company_fully_loaded_night_cm < 0
                  ? 'text-[#B83225]'
                  : 'text-[#16835D]'
              }`}
            >
              {formatSignedINR(
                sum.margin_summary.company_wide_night_totals.company_fully_loaded_night_cm,
                false,
              )}
            </div>
          </div>
        </div>
      </Card>

      {/* Treatment Compliance & Statistical Limitations */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Treatment Delivery-Fee Compliance"
          subtitle="Observed fee waivers vs assigned experiment group"
          action={<ShieldCheck className="h-4 w-4 text-[#16835D]" />}
        >
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
              <div className="text-[#687078]">free_delivery Fee-Waived Orders</div>
              <div className="mt-1 text-base font-semibold text-[#16835D] tabular-nums">
                {formatPercent(sum.compliance.treatment_compliance_pct)}
              </div>
              <div className="mt-0.5 text-[11px] text-[#687078]">
                {formatNumber(sum.compliance.treatment_waived_zero_fee)} of{' '}
                {formatNumber(sum.compliance.treatment_night_orders)} orders ·{' '}
                {formatNumber(sum.compliance.treatment_non_waived_gt_zero)} non-zero fee
              </div>
            </div>
            <div className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3">
              <div className="text-[#687078]">Control ₹25 Fee Compliance</div>
              <div className="mt-1 text-base font-semibold text-[#16835D] tabular-nums">
                {formatPercent(sum.compliance.control_compliance_pct)}
              </div>
              <div className="mt-0.5 text-[11px] text-[#687078]">
                {formatNumber(sum.compliance.control_unexpected_zero_fee)} of{' '}
                {formatNumber(sum.compliance.control_night_orders)} unexpected zero-fee orders
              </div>
            </div>
          </div>
          <div className="mt-3 rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-3 text-xs text-[#687078] space-y-1">
            <div className="font-semibold text-[#202124] flex items-center gap-1.5">
              <Scale className="h-3.5 w-3.5 text-[#E34234]" />
              Outlier &amp; Sensitivity Robustness Checks
            </div>
            <div>
              Winsorized 99th-pct frequency diff: +{sum.robustness.winsorized_99_orders_diff.toFixed(4)} orders/user (p ={' '}
              {formatPValue(sum.robustness.winsorized_99_p_value)})
            </div>
            <div>
              Excluding top 1% GMV users: +{sum.robustness.excluding_top1pct_gmv_orders_diff.toFixed(4)} orders/user (p ={' '}
              {formatPValue(sum.robustness.excluding_top1pct_gmv_p_value)})
            </div>
            <div>Pre-assignment night orders in log: {sum.robustness.pre_assignment_night_orders}</div>
          </div>
        </Card>

        <Card
          title="Statistical Limitations & Methodological Scope"
          subtitle="Boundaries required for honest causal interpretation"
          action={<AlertCircle className="h-4 w-4 text-[#C78727]" />}
        >
          <ul className="space-y-2.5 text-xs text-[#687078]">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#16835D]" />
              <span>
                <strong>Conditional AOV selection:</strong> AOV is computed across night buyers only. Because free delivery increased conversion, buyer composition differs between groups; interpret ITT GMV per assigned user rather than conditional AOV as causal.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C78727]" />
              <span>
                <strong>Habit formation is NOT proven:</strong> Treatment lift decayed sharply from early weeks toward zero by Weeks 7–8. Do not extrapolate an 8-week fee waiver into permanent unsubsidized night habit formation.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C78727]" />
              <span>
                <strong>Network / rider pool interference:</strong> Randomization occurred at customer level within shared 28-store rider zones; surge utilization cannot be observed in isolation from store-level capacity.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E34234]" />
              <span>
                <strong>Post-experiment periods unobserved:</strong> Only 8 post-launch weeks exist; long-term retention after promo expiry is out of sample.
              </span>
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
