import axios from 'axios';
import type {
  AssistantChatResponse,
  AssistantStatusResponse,
  AssistantSuggestionItem,
  CityDetailResponse,
  CityMetricItem,
  CustomerCohortsResponse,
  CustomerOverlapResponse,
  CustomerRetentionResponse,
  CustomerRfmResponse,
  CustomerSegmentsResponse,
  DataQualityResponse,
  DocContentResponse,
  DocListItem,
  ExperimentMarginResponse,
  ExperimentRandomizationResponse,
  ExperimentSummaryResponse,
  ExperimentWeeklyResponse,
  ForecastCitiesResponse,
  ForecastHistoryResponse,
  ForecastHorizon,
  ForecastModelPerformanceResponse,
  ForecastOverviewResponse,
  ForecastScenario,
  GlobalFilters,
  HealthStatus,
  HourlyResponse,
  NightDayMetricItem,
  OverviewMetrics,
  QuestionAnswerItem,
  TrendsResponse,
  UnitEconomicsResponse,
} from '../types/analytics';

const rawApiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim();
const resolvedBaseUrl = rawApiBase
  ? rawApiBase.endsWith('/api')
    ? rawApiBase
    : `${rawApiBase.replace(/\/+$/, '')}/api`
  : '/api';

export const apiClient = axios.create({
  baseURL: resolvedBaseUrl,
  timeout: 120000,
});

export function extractApiError(err: unknown): string {
  if (axios.isCancel(err)) {
    return 'Request cancelled';
  }
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: string } | undefined)?.detail;
    if (detail) return detail;
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return 'An unexpected error occurred while loading analytics data.';
}

export function buildFilterParams(
  filters: GlobalFilters,
  options: {
    includeCity?: boolean;
    includeDateRange?: boolean;
    includeWeek?: boolean;
    includeHourBand?: boolean;
    includeExperimentGroup?: boolean;
  } = {},
): Record<string, string | number> {
  const {
    includeCity = true,
    includeDateRange = true,
    includeWeek = true,
    includeHourBand = true,
    includeExperimentGroup = true,
  } = options;

  const params: Record<string, string | number> = {};
  if (includeCity && filters.city) params.city = filters.city;
  if (includeWeek && filters.week) {
    params.week = Number(filters.week);
  } else if (includeDateRange) {
    if (filters.startDate) params.start_date = filters.startDate;
    if (filters.endDate) params.end_date = filters.endDate;
  }
  if (includeHourBand && filters.hourBand) params.hour_band = filters.hourBand;
  if (includeExperimentGroup && filters.experimentGroup) {
    params.experiment_group = filters.experimentGroup;
  }
  return params;
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>('/health', { signal });
  return data;
}

export async function fetchOverview(filters: GlobalFilters, signal?: AbortSignal): Promise<OverviewMetrics> {
  const { data } = await apiClient.get<OverviewMetrics>('/analytics/overview', {
    params: buildFilterParams(filters),
    signal,
  });
  return data;
}

export async function fetchCities(filters: GlobalFilters, signal?: AbortSignal): Promise<CityMetricItem[]> {
  const { data } = await apiClient.get<CityMetricItem[]>('/analytics/cities', {
    params: buildFilterParams(filters, { includeCity: false }),
    signal,
  });
  return data;
}

export async function fetchCityDetail(
  city: string,
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CityDetailResponse> {
  const { data } = await apiClient.get<CityDetailResponse>(`/analytics/cities/${encodeURIComponent(city)}`, {
    params: buildFilterParams(filters, { includeCity: false, includeHourBand: false }),
    signal,
  });
  return data;
}

export async function fetchNightDay(filters: GlobalFilters, signal?: AbortSignal): Promise<NightDayMetricItem[]> {
  const { data } = await apiClient.get<NightDayMetricItem[]>('/analytics/night-day', {
    params: buildFilterParams(filters, { includeHourBand: false }),
    signal,
  });
  return data;
}

export async function fetchHourly(filters: GlobalFilters, signal?: AbortSignal): Promise<HourlyResponse> {
  const { data } = await apiClient.get<HourlyResponse>('/analytics/hourly', {
    params: buildFilterParams(filters, { includeHourBand: false }),
    signal,
  });
  return data;
}

export async function fetchTrends(filters: GlobalFilters, signal?: AbortSignal): Promise<TrendsResponse> {
  const { data } = await apiClient.get<TrendsResponse>('/analytics/trends', {
    params: buildFilterParams(filters),
    signal,
  });
  return data;
}

export async function fetchUnitEconomics(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<UnitEconomicsResponse> {
  const { data } = await apiClient.get<UnitEconomicsResponse>('/analytics/unit-economics', {
    params: buildFilterParams(filters),
    signal,
  });
  return data;
}

export async function fetchQuestions(filters: GlobalFilters, signal?: AbortSignal): Promise<QuestionAnswerItem[]> {
  const { data } = await apiClient.get<QuestionAnswerItem[]>('/analytics/questions', {
    params: buildFilterParams(filters, {
      includeWeek: false,
      includeHourBand: false,
      includeExperimentGroup: false,
    }),
    signal,
  });
  return data;
}

export async function fetchDataQuality(signal?: AbortSignal): Promise<DataQualityResponse> {
  const { data } = await apiClient.get<DataQualityResponse>('/analytics/data-quality', { signal });
  return data;
}

export async function fetchCustomerRetention(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CustomerRetentionResponse> {
  const { data } = await apiClient.get<CustomerRetentionResponse>('/analytics/customers/retention', {
    params: buildFilterParams(filters, { includeWeek: false, includeHourBand: false }),
    signal,
  });
  return data;
}

export async function fetchDocsList(signal?: AbortSignal): Promise<DocListItem[]> {
  const { data } = await apiClient.get<DocListItem[]>('/analytics/docs', { signal });
  return data;
}

export async function fetchDocContent(docId: string, signal?: AbortSignal): Promise<DocContentResponse> {
  const { data } = await apiClient.get<DocContentResponse>(`/analytics/docs/${encodeURIComponent(docId)}`, { signal });
  return data;
}

export async function fetchExperimentSummary(
  city?: string,
  signal?: AbortSignal,
): Promise<ExperimentSummaryResponse> {
  const { data } = await apiClient.get<ExperimentSummaryResponse>('/analytics/experiment', {
    params: city ? { city } : {},
    signal,
  });
  return data;
}

export async function fetchExperimentRandomization(
  city?: string,
  signal?: AbortSignal,
): Promise<ExperimentRandomizationResponse> {
  const { data } = await apiClient.get<ExperimentRandomizationResponse>('/analytics/experiment/randomization', {
    params: city ? { city } : {},
    signal,
  });
  return data;
}

export async function fetchExperimentWeekly(
  city?: string,
  signal?: AbortSignal,
): Promise<ExperimentWeeklyResponse> {
  const { data } = await apiClient.get<ExperimentWeeklyResponse>('/analytics/experiment/weekly', {
    params: city ? { city } : {},
    signal,
  });
  return data;
}

export async function fetchExperimentMargin(
  city?: string,
  signal?: AbortSignal,
): Promise<ExperimentMarginResponse> {
  const { data } = await apiClient.get<ExperimentMarginResponse>('/analytics/experiment/margin', {
    params: city ? { city } : {},
    signal,
  });
  return data;
}

export async function fetchCustomerOverlap(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CustomerOverlapResponse> {
  const { data } = await apiClient.get<CustomerOverlapResponse>('/analytics/customers/overlap', {
    params: buildFilterParams(filters, {
      includeWeek: false,
      includeHourBand: false,
      includeExperimentGroup: false,
    }),
    signal,
  });
  return data;
}

export async function fetchCustomerSegments(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CustomerSegmentsResponse> {
  const { data } = await apiClient.get<CustomerSegmentsResponse>('/analytics/customers/segments', {
    params: buildFilterParams(filters, {
      includeWeek: false,
      includeHourBand: false,
      includeExperimentGroup: false,
    }),
    signal,
  });
  return data;
}

export async function fetchCustomerRfm(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CustomerRfmResponse> {
  const { data } = await apiClient.get<CustomerRfmResponse>('/analytics/customers/rfm', {
    params: buildFilterParams(filters, {
      includeWeek: false,
      includeHourBand: false,
      includeExperimentGroup: false,
    }),
    signal,
  });
  return data;
}

export async function fetchCustomerCohorts(
  filters: GlobalFilters,
  signal?: AbortSignal,
): Promise<CustomerCohortsResponse> {
  const { data } = await apiClient.get<CustomerCohortsResponse>('/analytics/customers/cohorts', {
    params: buildFilterParams(filters, {
      includeWeek: false,
      includeHourBand: false,
      includeExperimentGroup: false,
    }),
    signal,
  });
  return data;
}

export async function fetchForecastOverview(
  options: { city?: string; horizonDays: ForecastHorizon; scenario: ForecastScenario },
  signal?: AbortSignal,
): Promise<ForecastOverviewResponse> {
  const params: Record<string, string | number> = {
    horizon_days: options.horizonDays,
    scenario: options.scenario,
  };
  if (options.city) params.city = options.city;
  const { data } = await apiClient.get<ForecastOverviewResponse>('/analytics/forecast', {
    params,
    signal,
  });
  return data;
}

export async function fetchForecastCities(
  options: { horizonDays: ForecastHorizon; scenario: ForecastScenario },
  signal?: AbortSignal,
): Promise<ForecastCitiesResponse> {
  const { data } = await apiClient.get<ForecastCitiesResponse>('/analytics/forecast/cities', {
    params: { horizon_days: options.horizonDays, scenario: options.scenario },
    signal,
  });
  return data;
}

export async function fetchForecastModelPerformance(
  signal?: AbortSignal,
): Promise<ForecastModelPerformanceResponse> {
  const { data } = await apiClient.get<ForecastModelPerformanceResponse>(
    '/analytics/forecast/model-performance',
    { signal },
  );
  return data;
}

export async function fetchForecastHistory(
  city?: string,
  signal?: AbortSignal,
): Promise<ForecastHistoryResponse> {
  const { data } = await apiClient.get<ForecastHistoryResponse>('/analytics/forecast/history', {
    params: city ? { city } : {},
    signal,
  });
  return data;
}

export async function fetchAssistantStatus(signal?: AbortSignal): Promise<AssistantStatusResponse> {
  const { data } = await apiClient.get<AssistantStatusResponse>('/assistant/status', { signal });
  return data;
}

export async function fetchAssistantSuggestions(
  signal?: AbortSignal,
): Promise<AssistantSuggestionItem[]> {
  const { data } = await apiClient.get<AssistantSuggestionItem[]>('/assistant/suggestions', {
    signal,
  });
  return data;
}

export async function postAssistantChat(payload: {
  message: string;
  conversation_id?: string | null;
  active_filters?: Record<string, string | number | undefined>;
}): Promise<AssistantChatResponse> {
  const { data } = await apiClient.post<AssistantChatResponse>('/assistant/chat', payload, {
    timeout: 90000,
  });
  return data;
}

export async function postAssistantFeedback(payload: {
  conversation_id: string;
  message_index: number;
  helpful: boolean;
  comment?: string;
}): Promise<{ status: string; total_feedback_count: number }> {
  const { data } = await apiClient.post<{ status: string; total_feedback_count: number }>(
    '/assistant/feedback',
    payload,
  );
  return data;
}
