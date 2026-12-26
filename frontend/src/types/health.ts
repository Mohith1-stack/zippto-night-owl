export interface HealthResponse {
  status: 'ok' | 'degraded'
  service: string
  version: string
  environment: string
  database: 'connected' | 'disconnected'
  database_detail: string | null
  timestamp_utc: string
}

export interface ApiErrorPayload {
  error?: string
  message?: string
}
