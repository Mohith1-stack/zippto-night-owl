export type CanonicalCity = 'Bengaluru' | 'Mumbai' | 'Gurugram' | 'Hyderabad';
export type ExperimentGroup = 'control' | 'free_delivery';
export type PeriodPreset = 'since_launch' | 'all_16_weeks' | 'custom';

export interface GlobalFilters {
  period: PeriodPreset;
  city: CanonicalCity | '';
  startDate: string;
  endDate: string;
  week: string; // '' or '1'..'16'
  hourBand: string; // '' or hour_band string
  experimentGroup: ExperimentGroup | '';
}

export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: 'connected' | 'disconnected' | string;
  database_detail: string;
  analytics_source: 'postgresql' | 'local_sqlite_test_db' | 'unavailable' | string;
  timestamp_utc: string;
}

export interface OverviewMetrics {
  filters: Record<string, string | null>;
  delivered_orders: number;
  unique_customers: number;
  night_orders: number;
  day_orders: number;
  night_share_pct: number;
  gross_gmv: number;
  refunded_gmv: number;
  net_gmv: number;
  refund_rate_pct: number;
  aov_gross_gmv: number;
  on_time_pct: number;
  repeat_rate_pct: number;
  night_repeat_rate_pct: number;
  total_contribution_margin: number;
  contribution_margin_per_order: number;
}

export interface CityMetricItem {
  rank_by_net_gmv: number;
  city: string;
  delivered_orders: number;
  night_orders: number;
  gross_gmv: number;
  refunded_gmv: number;
  net_gmv: number;
  refund_rate_pct: number;
  aov_gross_gmv: number;
  night_aov: number;
  on_time_pct: number;
  total_contribution_margin: number;
  day_cm_per_order: number;
  night_contribution_margin: number;
  night_cm_per_order: number;
}

export interface NightDayMetricItem {
  day_part: 'Night' | 'Day' | string;
  delivered_orders: number;
  unique_customers: number;
  gross_gmv: number;
  refunded_gmv: number;
  refund_count: number;
  refund_rate_pct: number;
  net_gmv: number;
  aov_gross_gmv: number;
  on_time_pct: number;
  contribution_margin: number;
  contribution_margin_per_order: number;
}

export interface HourlyMetricItem {
  hour_key: number;
  day_part: 'Night' | 'Day' | string;
  hour_band: string;
  delivered_orders: number;
  gross_gmv: number;
  refunded_gmv: number;
  refund_rate_pct: number;
  aov_gross_gmv: number;
  on_time_pct: number;
  net_rev_per_order: number;
  rider_cost_per_order: number;
  cm_per_order: number;
}

export interface EconRow {
  segment: string;
  city?: string;
  day_part?: string;
  hour_band?: string;
  delivered_orders: number;
  gmv: number;
  discounts: number;
  discount_pct_of_gmv: number;
  gross_profit: number;
  delivery_fee_revenue: number;
  net_revenue: number;
  rider_costs: number;
  packaging_costs: number;
  night_store_costs: number;
  contribution_margin: number;
  contribution_margin_per_order: number;
  rider_cost_per_order: number;
  packaging_cost_per_order: number;
}

export interface HourlyResponse {
  by_hour: HourlyMetricItem[];
  by_hour_band: EconRow[];
}

export interface DailyTrendItem {
  order_date: string;
  total_orders: number;
  night_orders: number;
  day_orders: number;
  gross_gmv: number;
  net_gmv: number;
}

export interface WeeklyTrendItem {
  week_num: number;
  week_start: string;
  total_orders: number;
  night_orders: number;
  day_orders: number;
  gross_gmv: number;
  net_gmv: number;
  night_cm: number;
}

export interface TrendsResponse {
  daily: DailyTrendItem[];
  weekly: WeeklyTrendItem[];
}

export interface CityDetailResponse {
  city: string;
  by_hour: HourlyMetricItem[];
  daily: DailyTrendItem[];
  weekly: WeeklyTrendItem[];
}

export interface StoreNightSummaryItem {
  city: string;
  stores_count: number;
  store_nights: number;
  zero_order_nights: number;
  total_fixed_cost: number;
  total_night_orders: number;
  avg_orders_per_store_night: number;
  fixed_cost_per_order: number;
}

export interface UnitEconomicsResponse {
  day_vs_night: EconRow[];
  by_city: EconRow[];
  by_hour_band: EconRow[];
  by_city_hour_band: EconRow[];
  store_nights_summary: StoreNightSummaryItem[];
  reconciliation: {
    total_eligible_store_night_cost: number;
    applicable_store_night_cost: number;
    sum_city_night_store_cost: number;
    sum_hour_band_night_store_cost: number;
    reconciled: boolean;
  };
}

export interface QuestionAnswerItem {
  question_number: number;
  business_question: string;
  metric_definition: string;
  sql_file: string;
  sql_query: string;
  answer: string;
  data: Record<string, unknown>[];
  source_tables: string[];
  explanation: string;
  validation_status: string;
}

export interface DataQualityResponse {
  raw_summary: {
    raw_rows: number;
    unique_order_ids: number;
    duplicates_removed: number;
    explicit_utc_rows: number;
    city_normalization_count?: number;
    invalid_timestamp_count?: number;
    test_orders_excluded?: number;
    refund_records?: number;
    cancelled_orders?: number;
    delivered_orders?: number;
  };
  cleaning_funnel: Array<{
    stage: string;
    rows_before: number;
    rows_affected: number;
    rows_after: number;
  }>;
  warehouse_loads: Array<{
    table_name: string;
    inserted_rows: number;
    updated_rows: number;
    skipped_rows: number;
    target_row_count: number;
  }>;
}

export interface CustomerRetentionResponse {
  summary: {
    total_customers: number;
    night_customers: number;
    repeat_night_customers: number;
    one_time_night_customers: number;
    total_night_orders: number;
    night_repeat_rate_pct: number;
    night_orders_per_night_buyer: number;
  };
  frequency_distribution: Array<{
    bucket: string;
    customers: number;
  }>;
  weekly_new_vs_returning: Array<{
    week_num: number;
    active_night_customers: number;
    new_night_customers: number;
    returning_night_customers: number;
  }>;
  cohort_retention: Array<{
    cohort_week: number;
    cohort_users: number;
    week_offset: number;
    active_users: number;
    retention_pct: number;
  }>;
  daytime_purchasing_overlap: Array<{
    segment: string;
    customers: number;
    pre_launch_day_orders_per_user: number;
    post_launch_day_orders_per_user: number;
    delta_day_orders_per_user: number;
  }>;
}

export interface DocListItem {
  doc_id: string;
  title: string;
  available: boolean;
  relative_path: string;
}

export interface DocContentResponse {
  doc_id: string;
  title: string;
  relative_path: string;
  content: string;
}

export interface ExperimentRandomizationResponse {
  experimental_unit: string;
  total_assigned_users: number;
  treatment_users: number;
  control_users: number;
  treatment_pct: number;
  control_pct: number;
  allocation_ratio_t_to_c: number;
  diff_from_50_50_pp: number;
  srm_binomial_p_value: number;
  city_chi2: number;
  city_chi2_p_value: number;
  city_balance: Array<{
    city: string;
    treatment_pct: number;
    control_pct: number;
    smd: number;
  }>;
  baseline_covariates: Array<{
    covariate: string;
    label: string;
    control_mean: number;
    treatment_mean: number;
    smd: number;
    abs_smd: number;
    p_value: number;
    notable_imbalance: boolean;
  }>;
  duplicate_assignments: number;
}

export interface ExperimentWeeklyRow {
  exp_week: number;
  dataset_week: number;
  week_start: string;
  week_end: string;
  treatment_users: number;
  control_users: number;
  treatment_orders: number;
  control_orders: number;
  treatment_orders_per_user: number;
  control_orders_per_user: number;
  abs_lift: number;
  abs_ci_95_low: number;
  abs_ci_95_high: number;
  rel_lift_pct: number;
  rel_ci_95_low: number;
  rel_ci_95_high: number;
  raw_p_value: number;
  holm_adjusted_p_value: number;
}

export interface ExperimentWeeklyResponse {
  weekly_effects: ExperimentWeeklyRow[];
  interaction_model_clustered: {
    baseline_week1_lift: number;
    baseline_week1_p_value: number;
    joint_wald_stat: number;
    joint_wald_p_value: number;
    week_interactions_vs_week1: Record<string, { coef: number; se: number; p_value: number }>;
  };
  linear_decay_model_clustered: {
    intercept_week1_lift: number;
    control_weekly_slope: number;
    treat_x_week_slope: number;
    treat_x_week_se: number;
    treat_x_week_p_value: number;
  };
  early_vs_late_comparison: {
    early_wks_1_2_orders_per_user_lift: number;
    late_wks_7_8_orders_per_user_lift: number;
    change_late_minus_early: number;
    decay_p_value: number;
  };
}

export interface ExperimentGroupMargin {
  experiment_group: string;
  assigned_users: number;
  night_delivered_orders: number;
  gmv: number;
  goods_margin: number;
  discounts: number;
  delivery_fee_revenue: number;
  net_revenue: number;
  rider_costs: number;
  packaging_costs: number;
  variable_contribution_margin: number;
  variable_cm_per_assigned_user: number;
  variable_cm_per_night_order: number;
  descriptive_allocated_store_cost: number;
  descriptive_fully_loaded_cm: number;
  descriptive_fully_loaded_cm_per_order: number;
}

export interface ExperimentMarginResponse {
  accounting_note: string;
  groups: ExperimentGroupMargin[];
  causal_variable_cm_per_user_diff: {
    control_mean: number;
    treatment_mean: number;
    abs_diff: number;
    ci_95_low: number;
    ci_95_high: number;
    rel_lift_pct: number;
    rel_ci_95_low: number;
    rel_ci_95_high: number;
    bootstrap_se: number;
    p_value: number;
  };
  variable_cm_per_order_diff: {
    control_ratio: number;
    treatment_ratio: number;
    abs_diff: number;
    ci_95_low: number;
    ci_95_high: number;
    rel_diff_pct: number;
    rel_ci_95_low: number;
    rel_ci_95_high: number;
  };
  company_wide_night_totals: {
    total_night_orders: number;
    total_variable_cm: number;
    total_fixed_store_night_cost_counted_once: number;
    company_fully_loaded_night_cm: number;
  };
}

export interface ExperimentSummaryResponse {
  population: {
    scope_city: string;
    total_assigned_users: number;
    treatment_users: number;
    control_users: number;
    observation_start: string;
    observation_end: string | null;
  };
  primary_outcome: {
    name: string;
    hypothesis: { h0: string; h1: string };
    control_mean: number;
    treatment_mean: number;
    abs_diff: number;
    ci_95_low: number;
    ci_95_high: number;
    rel_lift_pct: number;
    rel_ci_95_low: number;
    rel_ci_95_high: number;
    bootstrap_se: number;
    treatment_total_orders: number;
    control_total_orders: number;
    permutation_p_value: number;
    welch_p_value: number;
    poisson_irr: number;
    poisson_p_value: number;
    covariate_adjusted_ols_diff: number;
    covariate_adjusted_ols_se: number;
    covariate_adjusted_ols_p_value: number;
  };
  secondary_outcomes: {
    conversion: {
      name: string;
      treatment_users: number;
      control_users: number;
      treatment_converters: number;
      control_converters: number;
      treatment_non_converters: number;
      control_non_converters: number;
      treatment_rate: number;
      control_rate: number;
      abs_diff_pp: number;
      ci_95_newcombe_low_pp: number;
      ci_95_newcombe_high_pp: number;
      rel_lift_pct: number;
      z_stat: number;
      p_value: number;
      fisher_p_value: number;
    };
    aov_and_itt_gmv: {
      conditional_aov_descriptive: {
        note: string;
        control_ratio: number;
        treatment_ratio: number;
        abs_diff: number;
        ci_95_low: number;
        ci_95_high: number;
        rel_diff_pct: number;
        rel_ci_95_low: number;
        rel_ci_95_high: number;
        order_level_permutation_p_value: number;
      };
      itt_gross_gmv_per_user: {
        control_mean: number;
        treatment_mean: number;
        abs_diff: number;
        ci_95_low: number;
        ci_95_high: number;
        rel_lift_pct: number;
        rel_ci_95_low: number;
        rel_ci_95_high: number;
        bootstrap_se: number;
        p_value: number;
      };
    };
    variable_cm_per_user: ExperimentMarginResponse['causal_variable_cm_per_user_diff'];
    variable_cm_per_order: ExperimentMarginResponse['variable_cm_per_order_diff'];
  };
  multiple_testing_holm_bonferroni: {
    raw_p_values: Record<string, number>;
    holm_adjusted_p_values: Record<string, number>;
  };
  margin_summary: ExperimentMarginResponse;
  compliance: {
    treatment_night_orders: number;
    treatment_waived_zero_fee: number;
    treatment_non_waived_gt_zero: number;
    treatment_compliance_pct: number;
    control_night_orders: number;
    control_charged_expected_25: number;
    control_unexpected_zero_fee: number;
    control_compliance_pct: number;
    treatment_night15_promo_pct: number;
    control_night15_promo_pct: number;
  };
  robustness: {
    winsorized_99_orders_diff: number;
    winsorized_99_p_value: number;
    excluding_top1pct_gmv_orders_diff: number;
    excluding_top1pct_gmv_p_value: number;
    pre_assignment_night_orders: number;
    equal_observation_days: number;
  };
}

export type ForecastHorizon = 7 | 14 | 21 | 28;
export type ForecastScenario = 'baseline' | 'promo_expiry_minus_10pct' | 'growth_plus_10pct';

export interface OverlapGroupStats {
  group: string;
  customers: number;
  customer_share_pct: number;
  daytime_active_customers: number;
  daytime_conversion_pct: number;
  daytime_delivered_orders: number;
  daytime_orders_per_customer: number;
  daytime_gmv: number;
  daytime_gmv_per_customer: number;
  daytime_aov: number;
  avg_daytime_order_frequency_active: number;
  repeat_daytime_customers: number;
  repeat_daytime_pct: number;
}

export interface ChannelPartitionRow {
  segment: string;
  customers: number;
  customer_share_pct: number;
  delivered_orders: number;
  night_orders: number;
  day_orders: number;
  gmv: number;
  net_gmv: number;
  aov: number;
  orders_per_customer: number;
  night_order_share_pct: number;
  day_order_share_pct: number;
  variable_contribution_margin: number;
}

export interface CustomerOverlapResponse {
  scope: Record<string, string | null>;
  total_customers: number;
  causal_caveat: string;
  night_vs_non_night: OverlapGroupStats[];
  channel_partition: ChannelPartitionRow[];
}

export interface CustomerSegmentsResponse {
  scope: Record<string, string | null>;
  total_customers: number;
  high_frequency_threshold_orders: number;
  night_frequency_quantiles: Record<string, number>;
  accounting_note: string;
  channel_segments: ChannelPartitionRow[];
  night_depth_segments: ChannelPartitionRow[];
}

export interface RfmSegmentRow {
  rfm_segment: string;
  rule_summary: string;
  customers: number;
  buyer_share_pct: number;
  avg_recency_days: number;
  avg_frequency: number;
  avg_monetary: number;
  total_gmv: number;
  night_buyer_share_pct: number;
}

export interface CustomerRfmResponse {
  scope: Record<string, string | null>;
  as_of_date: string;
  active_buyers: number;
  zero_order_customers: number;
  disclaimer: string;
  thresholds: {
    recency_days_quintiles?: number[];
    frequency_quintiles?: number[];
    monetary_inr_quintiles?: number[];
  };
  segments: RfmSegmentRow[];
  recency_histogram: Array<{ bucket: string; customers: number }>;
  frequency_histogram: Array<{ bucket: string; customers: number }>;
}

export interface CohortSummaryRow {
  cohort_week: number;
  week_start: string;
  cohort_size: number;
  week1_eligible: boolean;
  week1_retention_pct: number | null;
  week2_eligible: boolean;
  week2_retention_pct: number | null;
  repeat_buyers: number;
  repeat_purchase_pct: number;
  reactivated_users: number;
}

export interface CustomerCohortsResponse {
  scope: Record<string, string | null>;
  max_observable_week: number;
  metric_distinctions: Record<string, string>;
  cohort_summaries: CohortSummaryRow[];
  matrix: Array<{
    cohort_week: number;
    cohort_size: number;
    week_offset: number;
    calendar_week: number;
    active_users: number;
    retention_pct: number;
    eligible: boolean;
  }>;
  weekly_returning_trend: Array<{
    week_num: number;
    week_start: string;
    active_night_customers: number;
    new_night_customers: number;
    returning_night_customers: number;
  }>;
}

export interface BacktestMetricRow {
  model_name: string;
  display_name: string;
  scope: string;
  n_eval_points: number;
  mae: number;
  rmse: number;
  wape_pct: number;
  mase: number;
  bias: number;
  pi_80_coverage_pct: number | null;
  pi_95_coverage_pct: number | null;
}

export interface DailyForecastPoint {
  date: string;
  weekday: string;
  horizon_day: number;
  forecast_week: number;
  city: string;
  point_forecast: number;
  point_forecast_rounded: number;
  pi_80_low: number;
  pi_80_high: number;
  pi_95_low: number;
  pi_95_high: number;
  is_baseline: boolean;
}

export interface WeeklyForecastSummary {
  forecast_week: number;
  week_start: string;
  week_end: string;
  total_point_forecast: number;
  total_point_rounded: number;
  pi_80_low: number;
  pi_80_high: number;
  pi_95_low: number;
  pi_95_high: number;
  by_city: Record<string, number>;
}

export interface ForecastOverviewResponse {
  model_version: string;
  generated_at_utc: string;
  training_start_date: string;
  training_end_date: string;
  training_days: number;
  forecast_start_date: string;
  forecast_end_date: string;
  horizon_days: number;
  city_scope: string;
  scenario: ForecastScenario;
  selected_model: string;
  selected_model_display: string;
  selection_rationale: string;
  summary: {
    total_forecast_orders: number;
    total_forecast_orders_rounded: number;
    expected_weekly_orders: number;
    avg_daily_orders: number;
    highest_demand_city: string;
    backtest_mae: number;
    backtest_rmse: number;
    backtest_wape_pct: number;
    backtest_mase: number;
    backtest_bias: number;
    pi_80_total_low: number;
    pi_80_total_high: number;
    pi_95_total_low: number;
    pi_95_total_high: number;
  };
  assumptions: string[];
  limitations: string[];
  daily_forecasts: DailyForecastPoint[];
  weekly_forecasts: WeeklyForecastSummary[];
}

export interface ForecastCitiesResponse {
  model_version: string;
  forecast_start_date: string;
  forecast_end_date: string;
  horizon_days: number;
  selected_model: string;
  reconciled_total_equals_city_sum: boolean;
  city_totals: Array<{
    city: string;
    total_point_forecast: number;
    total_point_rounded: number;
    avg_daily_orders: number;
    share_pct: number;
    pi_80_low: number;
    pi_80_high: number;
    pi_95_low: number;
    pi_95_high: number;
  }>;
  daily_by_city: DailyForecastPoint[];
}

export interface ForecastModelPerformanceResponse {
  model_version: string;
  evaluation_method: string;
  min_train_days: number;
  eval_horizon_days: number;
  num_folds: number;
  selected_model: string;
  selection_rationale: string;
  overall_comparison: BacktestMetricRow[];
  city_comparison: BacktestMetricRow[];
  fold_details: Array<Record<string, unknown>>;
}

export interface ForecastHistoryResponse {
  training_start_date: string;
  training_end_date: string;
  total_days: number;
  total_night_orders: number;
  diagnostics: Array<{
    scope: string;
    days: number;
    total_orders: number;
    mean_daily_orders: number;
    std_daily_orders: number;
    variance: number;
    dispersion_ratio_var_over_mean: number;
    min_daily: number;
    max_daily: number;
    zero_demand_days: number;
    iqr_outlier_days: number;
    acf_lag1: number;
    acf_lag7: number;
    linear_trend_slope_per_day: number;
    linear_trend_p_value: number;
  }>;
  weekday_profile: Array<{
    weekday_idx: number;
    weekday: string;
    avg_night_orders: number;
    std_night_orders: number;
  }>;
  weekly_trend: Array<{
    week_num: number;
    week_start: string;
    week_end: string;
    night_orders: number;
    avg_daily_orders: number;
    wow_change_pct: number | null;
  }>;
  daily_history: Array<{
    date: string;
    weekday: string;
    week_num: number;
    night_orders: number;
  }>;
}

export interface AssistantEvidence {
  source_type: 'sql_query' | 'analytics_service' | 'analytical_report' | 'audit_log';
  source_name: string;
  metric_or_query_id: string;
  reporting_period: string;
  applied_filters: Record<string, unknown>;
  data_source: string;
  verification_status: string;
  sql_query?: string | null;
}

export interface AssistantChartSpec {
  chart_id: string;
  chart_type: 'kpi' | 'bar' | 'line' | 'pie' | 'table' | 'waterfall' | 'forecast';
  title: string;
  subtitle?: string | null;
  x_key?: string | null;
  y_format: 'number' | 'inr' | 'percent';
  series: Array<{ data_key: string; label: string; color: string }>;
  data: Array<Record<string, unknown>>;
  columns: Array<{ key: string; label: string }>;
}

export interface AssistantChatResponse {
  conversation_id: string;
  answer: string;
  answer_type:
    | 'observed'
    | 'derived'
    | 'statistical_inference'
    | 'historical_forecast'
    | 'hypothetical_scenario'
    | 'clarification'
    | 'unsupported';
  query_plan: {
    intent: string;
    selected_tools: string[];
    filters: Record<string, unknown>;
    clarification_required: boolean;
  };
  evidence: AssistantEvidence[];
  metrics: Array<{ label: string; value: string }>;
  charts: AssistantChartSpec[];
  assumptions: string[];
  limitations: string[];
  executed_tools: string[];
  execution_status: string;
  provider_mode: string;
}

export interface AssistantStatusResponse {
  status: string;
  analytics_source: string;
  database: string;
  provider_status: {
    configured: boolean;
    provider: string;
    model: string;
    base_url_host?: string | null;
    available: boolean;
    mode: string;
    detail: string;
  };
  available_tools: Array<{
    name: string;
    description: string;
    source_reference: string;
    allowed_filters: string[];
  }>;
}

export interface AssistantSuggestionItem {
  category: string;
  question: string;
}
