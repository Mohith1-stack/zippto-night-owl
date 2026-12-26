import { AlertCircle, CheckCircle2, Database, Server } from 'lucide-react'
import { Badge } from '../components/ui/Badge'
import { Card, CardContent, CardHeader } from '../components/ui/Card'
import type { HealthResponse } from '../types/health'

interface ModuleShellPageProps {
  title: string
  description: string
  targetPhase: string
  plannedEndpoints: string[]
  health: HealthResponse | null
  healthLoading: boolean
  healthError: string | null
}

export function ModuleShellPage({
  title,
  description,
  targetPhase,
  plannedEndpoints,
  health,
  healthLoading,
  healthError,
}: ModuleShellPageProps) {
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Badge tone="info" className="mb-2">
            {targetPhase} Module Shell
          </Badge>
          <h2 className="text-2xl font-semibold tracking-tight text-white">{title}</h2>
          <p className="mt-1 text-sm text-slate-400">{description}</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-sm font-semibold text-white">
              <Server className="h-4 w-4 text-indigo-400" />
              FastAPI Backend Connectivity
            </span>
            <Badge tone={healthError ? 'danger' : health ? 'success' : 'warning'}>
              {healthLoading ? 'Checking' : healthError ? 'Unreachable' : 'Operational'}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {healthError ? (
              <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-rose-200">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{healthError}</span>
              </div>
            ) : health ? (
              <dl className="space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <dt className="text-slate-400">Service</dt>
                  <dd className="font-mono text-slate-200">{health.service}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Version</dt>
                  <dd className="font-mono text-slate-200">{health.version}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Environment</dt>
                  <dd className="font-mono text-slate-200">{health.environment}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-400">Timestamp (UTC)</dt>
                  <dd className="font-mono text-slate-200">{health.timestamp_utc}</dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-slate-400">Probing `/api/health`...</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-sm font-semibold text-white">
              <Database className="h-4 w-4 text-emerald-400" />
              PostgreSQL Database Status
            </span>
            <Badge tone={health?.database === 'connected' ? 'success' : 'warning'}>
              {health?.database ?? 'pending'}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {health?.database === 'connected' ? (
              <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-emerald-200">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                <span className="font-mono break-all">{health.database_detail}</span>
              </div>
            ) : (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-amber-200">
                <p className="font-medium">Database not connected yet</p>
                <p className="mt-1 font-mono text-[11px] opacity-90">
                  {health?.database_detail ?? 'Configure DATABASE_URL in .env or start docker compose.'}
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <h3 className="text-sm font-semibold text-white">Phase 0 Scope & Upcoming API Contracts</h3>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-slate-300">
          <p className="text-xs text-slate-400">
            This route is intentionally initialized as a clean Phase 0 shell without placeholder business metrics.
            Validated analytics will stream from PostgreSQL via FastAPI in {targetPhase}.
          </p>
          <div className="flex flex-wrap gap-2">
            {plannedEndpoints.map((ep) => (
              <span
                key={ep}
                className="rounded-md border border-slate-700/80 bg-slate-900/80 px-2.5 py-1 font-mono text-xs text-indigo-300"
              >
                {ep}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
