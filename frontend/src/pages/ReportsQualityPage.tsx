import { useCallback, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Database,
  FileText,
  ShieldCheck,
  X,
} from 'lucide-react';
import { SECONDARY_BUTTON_CLASS } from '../animations/transitions';
import { MOTION_VARIANTS } from '../animations/variants';
import { ExpandablePanel } from '../components/motion/ExpandablePanel';
import { RevealSection } from '../components/motion/RevealSection';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { DataTable, type ColumnDef } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';
import { KpiCard } from '../components/ui/KpiCard';
import { PageSkeleton } from '../components/ui/Skeleton';
import { useFilters } from '../context/filterStore';
import { useToast } from '../context/toastStore';
import { useApiQuery } from '../hooks/useApiQuery';
import { formatNumber } from '../lib/format';
import {
  fetchDataQuality,
  fetchDocContent,
  fetchDocsList,
  fetchQuestions,
} from '../services/api';
import type { DocContentResponse } from '../types/analytics';

export default function ReportsQualityPage() {
  const { filters } = useFilters();
  const { pushToast } = useToast();
  const [expandedSqlIds, setExpandedSqlIds] = useState<Record<number, boolean>>({});
  const [activeDoc, setActiveDoc] = useState<DocContentResponse | null>(null);
  const [docLoading, setDocLoading] = useState<boolean>(false);

  const qFetcher = useCallback((s: AbortSignal) => fetchQuestions(filters, s), [filters]);
  const dqFetcher = useCallback((s: AbortSignal) => fetchDataQuality(s), []);
  const docsFetcher = useCallback((s: AbortSignal) => fetchDocsList(s), []);

  const qQ = useApiQuery(qFetcher);
  const dqQ = useApiQuery(dqFetcher);
  const docsQ = useApiQuery(docsFetcher);

  const toggleSql = (qNum: number) => {
    setExpandedSqlIds((prev) => ({ ...prev, [qNum]: !prev[qNum] }));
  };

  const handleCopySql = async (qNum: number, sql: string) => {
    try {
      await navigator.clipboard.writeText(sql);
      pushToast(`Copied Q${qNum} SQL query to clipboard`, 'success');
    } catch {
      pushToast('Clipboard unavailable in this browser context', 'warning');
    }
  };

  const openDocument = async (docId: string) => {
    setDocLoading(true);
    try {
      const content = await fetchDocContent(docId);
      setActiveDoc(content);
    } catch {
      pushToast('Unable to load document from backend', 'error');
    } finally {
      setDocLoading(false);
    }
  };

  const funnelCols: ColumnDef<{
    stage: string;
    rows_before: number;
    rows_affected: number;
    rows_after: number;
  }>[] = [
    { key: 'stage', header: 'Cleaning Stage', render: (r) => <span className="font-medium text-[#202124]">{r.stage}</span> },
    { key: 'rows_before', header: 'Rows Before', align: 'right', render: (r) => formatNumber(r.rows_before) },
    { key: 'rows_affected', header: 'Affected / Removed', align: 'right', render: (r) => <span className="text-[#C78727]">{formatNumber(r.rows_affected)}</span> },
    { key: 'rows_after', header: 'Rows After', align: 'right', render: (r) => <span className="text-[#16835D] font-medium">{formatNumber(r.rows_after)}</span> },
  ];

  const loadCols: ColumnDef<{
    table_name: string;
    inserted_rows: number;
    updated_rows: number;
    skipped_rows: number;
    target_row_count: number;
  }>[] = [
    { key: 'table_name', header: 'Warehouse Table', render: (r) => <span className="font-mono text-[#202124]">{r.table_name}</span> },
    { key: 'inserted_rows', header: 'Inserted', align: 'right', render: (r) => formatNumber(r.inserted_rows) },
    { key: 'updated_rows', header: 'Updated', align: 'right', render: (r) => formatNumber(r.updated_rows) },
    { key: 'skipped_rows', header: 'Skipped', align: 'right', render: (r) => formatNumber(r.skipped_rows) },
    { key: 'target_row_count', header: 'Final Table Rows', align: 'right', render: (r) => <span className="font-semibold text-[#202124]">{formatNumber(r.target_row_count)}</span> },
  ];

  if (qQ.error || dqQ.error) {
    return (
      <ErrorState
        message={qQ.error ?? dqQ.error ?? 'Failed to load reports'}
        onRetry={() => {
          qQ.refetch();
          dqQ.refetch();
        }}
      />
    );
  }
  if (qQ.loading || dqQ.loading || !qQ.data) {
    return <PageSkeleton cards={4} />;
  }

  const questions = qQ.data ?? [];
  const dq = dqQ.data;
  const docs = docsQ.data ?? [];

  return (
    <div className="space-y-6">
      {/* Section B Header: Data Quality Summary Cards */}
      {dq && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-8">
          <KpiCard
            staggerIndex={0}
            label="Raw Orders"
            value={formatNumber(dq.raw_summary.raw_rows)}
            description="Original CSV rows"
          />
          <KpiCard
            staggerIndex={1}
            label="Duplicates Removed"
            value={formatNumber(dq.raw_summary.duplicates_removed)}
            description="Exact + conflicting IDs"
            tone="warning"
          />
          <KpiCard
            staggerIndex={2}
            label="Explicit UTC Rows"
            value={formatNumber(dq.raw_summary.explicit_utc_rows)}
            description="Converted to IST"
            tone="accent"
          />
          <KpiCard
            staggerIndex={3}
            label="Cities Normalized"
            value={formatNumber(dq.raw_summary.city_normalization_count ?? 0)}
            description="13 forms -> 4 cities"
          />
          <KpiCard
            staggerIndex={4}
            label="Test Orders Excluded"
            value={formatNumber(dq.raw_summary.test_orders_excluded ?? 0)}
            description="Flagged is_test=True"
          />
          <KpiCard
            staggerIndex={5}
            label="Refund Records"
            value={formatNumber(dq.raw_summary.refund_records ?? 0)}
            description="Separated to fact_refunds"
          />
          <KpiCard
            staggerIndex={6}
            label="Cancelled Orders"
            value={formatNumber(dq.raw_summary.cancelled_orders ?? 0)}
            description="Excluded from delivered"
          />
          <KpiCard
            staggerIndex={7}
            label="Invalid Timestamps"
            value={formatNumber(dq.raw_summary.invalid_timestamp_count ?? 0)}
            description="Zero parse failures"
            tone="positive"
          />
        </div>
      )}

      {/* Section A: 12 Business Questions */}
      <Card
        title="The 12 Business Questions"
        subtitle="Verified answers and reproducible SQL queries; expand any row to inspect or copy SQL"
      >
        <div className="space-y-3">
          {questions.map((q) => {
            const isOpen = Boolean(expandedSqlIds[q.question_number]);
            return (
              <div
                key={q.question_number}
                className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-4 transition-colors hover:border-[#E34234]/50"
              >
                <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-start">
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="accent">Q{q.question_number}</Badge>
                      <Badge tone={q.validation_status.toLowerCase().includes('verif') || q.validation_status.toLowerCase().includes('pass') ? 'positive' : 'neutral'}>
                        <CheckCircle2 className="h-3 w-3" />
                        {q.validation_status}
                      </Badge>
                      <span className="text-[11px] font-mono text-[#687078]">{q.sql_file}</span>
                    </div>
                    <h3 className="text-sm font-semibold text-[#202124]">{q.business_question}</h3>
                    <p className="text-xs text-[#687078]">
                      <strong className="text-[#687078]">Definition:</strong> {q.metric_definition}
                    </p>
                    <p className="text-xs text-[#687078]">{q.explanation}</p>
                  </div>

                  <div className="flex flex-col items-start gap-2 lg:items-end lg:max-w-md shrink-0">
                    <div className="rounded-md border border-[#E34234]/25 bg-[#FFF4F1] px-3 py-2 text-left lg:text-right">
                      <div className="text-[10px] tracking-wide text-[#687078] uppercase">Answer</div>
                      <div className="text-sm font-semibold text-[#202124] tabular-nums break-words">{q.answer}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => toggleSql(q.question_number)}
                        className={`inline-flex items-center gap-1 rounded-md border border-[#E7E2DC] bg-[#FFFFFF] px-2.5 py-1 text-xs text-[#687078] hover:border-[#E34234] hover:text-[#202124] ${SECONDARY_BUTTON_CLASS}`}
                      >
                        {isOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                        {isOpen ? 'Hide SQL' : 'Inspect SQL'}
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleCopySql(q.question_number, q.sql_query)}
                        className={`inline-flex items-center gap-1 rounded-md border border-[#E7E2DC] bg-[#FFFFFF] px-2.5 py-1 text-xs text-[#687078] hover:border-[#E34234] hover:text-[#202124] ${SECONDARY_BUTTON_CLASS}`}
                      >
                        <Copy className="h-3.5 w-3.5" />
                        Copy SQL
                      </button>
                    </div>
                  </div>
                </div>

                <ExpandablePanel open={isOpen}>
                  <div className="mt-3 rounded-md border border-[#E7E2DC] bg-[#FFFFFF] p-3">
                    <pre className="overflow-x-auto text-[11px] leading-relaxed font-mono text-[#687078]">
                      {q.sql_query}
                    </pre>
                  </div>
                </ExpandablePanel>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Section B: Data Quality Funnel & Warehouse Load Audit */}
      {dq && (
        <RevealSection>
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Card
            title="Data Cleaning Pipeline Funnel"
            subtitle="Deduplication, timezone normalization, refund, and test-order filtering"
            action={<ShieldCheck className="h-4 w-4 text-[#16835D]" />}
          >
            <DataTable
              rows={dq.cleaning_funnel}
              columns={funnelCols}
              rowKey={(r) => r.stage}
              pageSize={15}
            />
          </Card>

          <Card
            title="Warehouse Table Reconciliation"
            subtitle="Warehouse table counts reconciled against processed order records"
            action={<Database className="h-4 w-4 text-[#E34234]" />}
          >
            <DataTable
              rows={dq.warehouse_loads}
              columns={loadCols}
              rowKey={(r) => r.table_name}
              pageSize={15}
            />
          </Card>
        </div>
        </RevealSection>
      )}

      {/* Documentation Reports */}
      <RevealSection staggerIndex={1}>
      <Card
        title="Analytical Reports & Schemas"
        subtitle="Inspect verified analytical reports, data-quality logs, and database schemas"
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {docs.map((doc) => (
            <button
              key={doc.doc_id}
              type="button"
              disabled={!doc.available || docLoading}
              onClick={() => void openDocument(doc.doc_id)}
              className="flex flex-col items-start justify-between rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-4 text-left transition-colors hover:border-[#E34234] disabled:opacity-40"
            >
              <div className="flex w-full items-center justify-between">
                <FileText className="h-4 w-4 text-[#E34234]" />
                <Badge tone={doc.available ? 'positive' : 'negative'}>
                  {doc.available ? 'Available' : 'Missing'}
                </Badge>
              </div>
              <div className="mt-3 text-xs font-semibold text-[#202124]">{doc.title}</div>
              <div className="mt-1 truncate w-full text-[11px] font-mono text-[#687078]">
                {doc.relative_path}
              </div>
            </button>
          ))}
        </div>
      </Card>
      </RevealSection>

      {/* Document Viewer Modal */}
      {activeDoc && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={activeDoc.title}
          className={`fixed inset-0 z-50 flex items-center justify-center bg-[#202124]/50 p-4 ${MOTION_VARIANTS.modalBackdrop}`}
        >
          <div className={`flex max-h-[85vh] w-full max-w-4xl flex-col rounded-md border border-[#E7E2DC] bg-[#FFFFFF] shadow-2xl ${MOTION_VARIANTS.modalPanel}`}>
            <div className="flex items-center justify-between border-b border-[#E7E2DC] px-5 py-3.5">
              <div>
                <h3 className="text-sm font-semibold text-[#202124]">{activeDoc.title}</h3>
                <p className="text-[11px] font-mono text-[#687078]">{activeDoc.relative_path}</p>
              </div>
              <button
                type="button"
                onClick={() => setActiveDoc(null)}
                className="rounded-md border border-[#E7E2DC] bg-[#F8F6F2] p-1.5 text-[#687078] hover:text-[#202124]"
                aria-label="Close document viewer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="overflow-y-auto p-5">
              <pre className="whitespace-pre-wrap font-mono text-xs leading-relaxed text-[#202124]">
                {activeDoc.content}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
