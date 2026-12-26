import { useCallback, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Bot,
  ChevronDown,
  ChevronRight,
  Copy,
  Database,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  Wrench,
} from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { CHART_COLORS } from '../config/navigation';
import { useFilters } from '../context/filterStore';
import { useToast } from '../context/toastStore';
import { useApiQuery } from '../hooks/useApiQuery';
import { formatINR, formatNumber, toScalarNumber } from '../lib/format';
import {
  extractApiError,
  fetchAssistantStatus,
  fetchAssistantSuggestions,
  postAssistantChat,
  postAssistantFeedback,
} from '../services/api';
import type {
  AssistantChartSpec,
  AssistantChatResponse,
  AssistantSuggestionItem,
} from '../types/analytics';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  response?: AssistantChatResponse;
  feedback?: 'helpful' | 'not_helpful' | null;
}

interface ConversationSession {
  id: string;
  title: string;
  turns: ChatTurn[];
}

const ANSWER_TYPE_META: Record<
  AssistantChatResponse['answer_type'],
  { label: string; tone: 'positive' | 'accent' | 'warning' | 'negative' | 'neutral' }
> = {
  observed: { label: 'Observed Result', tone: 'positive' },
  derived: { label: 'Derived Metric', tone: 'accent' },
  statistical_inference: { label: 'Statistical Inference', tone: 'accent' },
  historical_forecast: { label: 'Historical Forecast (Cutoff 2026-11-22)', tone: 'warning' },
  hypothetical_scenario: { label: 'Hypothetical Scenario', tone: 'warning' },
  clarification: { label: 'Clarification Requested', tone: 'neutral' },
  unsupported: { label: 'Guardrail / Unsupported', tone: 'negative' },
};

function renderInlineCode(text: string) {
  return text.split(/(`[^`]+`)/g).map((seg, i) =>
    seg.startsWith('`') && seg.endsWith('`') && seg.length > 2 ? (
      <code
        key={i}
        className="rounded bg-[#172238] px-1.5 py-0.5 font-mono text-[11px] text-[#C4BCFF] tabular-nums"
      >
        {seg.slice(1, -1)}
      </code>
    ) : (
      <span key={i}>{seg}</span>
    ),
  );
}

function renderInlineMarkdown(text: string) {
  return text.split('\n').map((line, lIdx) => {
    const tokens = line.split(/(\*\*[^*]+\*\*)/g);
    return (
      <div key={lIdx} className={line.trim() === '' ? 'h-2' : 'leading-relaxed'}>
        {tokens.map((tok, tIdx) => {
          if (tok.startsWith('**') && tok.endsWith('**') && tok.length > 4) {
            return (
              <strong key={tIdx} className="font-semibold text-white">
                {renderInlineCode(tok.slice(2, -2))}
              </strong>
            );
          }
          return <span key={tIdx}>{renderInlineCode(tok)}</span>;
        })}
      </div>
    );
  });
}

function AssistantChartRenderer({ spec }: { spec: AssistantChartSpec }) {
  if (spec.chart_type === 'table') {
    const rows = spec.data.slice(0, 12);
    const cols = spec.columns;
    return (
      <div className="rounded-lg border border-[#243149] bg-[#080D19] p-3">
        <div className="mb-2 text-xs font-semibold text-slate-200">{spec.title}</div>
        {spec.subtitle && <div className="mb-2 text-[11px] text-slate-400">{spec.subtitle}</div>}
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-[11px]">
            <thead>
              <tr className="border-b border-[#243149] text-slate-400 uppercase">
                {cols.map((c) => (
                  <th key={c.key} className="px-2.5 py-1.5 whitespace-nowrap">
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#243149]/50">
              {rows.map((r, rIdx) => (
                <tr key={rIdx}>
                  {cols.map((c) => {
                    const v = r[c.key];
                    const rendered =
                      typeof v === 'number'
                        ? c.label.includes('₹')
                          ? formatINR(v, true)
                          : formatNumber(v, Number.isInteger(v) ? 0 : 2)
                        : String(v ?? '—');
                    return (
                      <td key={c.key} className="px-2.5 py-1.5 tabular-nums text-slate-200 whitespace-nowrap">
                        {rendered}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  const formatTick = (val: unknown) => {
    const n = Number(val ?? 0);
    if (spec.y_format === 'inr') return `₹${n}`;
    if (spec.y_format === 'percent') return `${n}%`;
    return String(n);
  };

  return (
    <div className="rounded-lg border border-[#243149] bg-[#080D19] p-3">
      <div className="mb-1 text-xs font-semibold text-slate-200">{spec.title}</div>
      {spec.subtitle && <div className="mb-2 text-[11px] text-slate-400">{spec.subtitle}</div>}
      <div className="h-60 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {spec.chart_type === 'line' || spec.chart_type === 'forecast' ? (
            <LineChart data={spec.data} margin={{ top: 10, right: 12, left: 0, bottom: 12 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey={spec.x_key ?? 'label'} stroke={CHART_COLORS.axis} fontSize={10} minTickGap={16} />
              <YAxis stroke={CHART_COLORS.axis} fontSize={10} tickFormatter={formatTick} />
              <Tooltip
                contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 11 }}
                formatter={(v, name) => [
                  spec.y_format === 'inr' ? formatINR(toScalarNumber(v), true) : formatNumber(toScalarNumber(v), 2),
                  String(name ?? ''),
                ]}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {spec.series.map((s) => (
                <Line
                  key={s.data_key}
                  type="monotone"
                  dataKey={s.data_key}
                  name={s.label}
                  stroke={s.color}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          ) : (
            <BarChart data={spec.data} margin={{ top: 10, right: 12, left: 0, bottom: 12 }}>
              <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey={spec.x_key ?? 'label'} stroke={CHART_COLORS.axis} fontSize={10} />
              <YAxis stroke={CHART_COLORS.axis} fontSize={10} tickFormatter={formatTick} />
              <Tooltip
                contentStyle={{ backgroundColor: CHART_COLORS.tooltipBg, borderColor: CHART_COLORS.tooltipBorder, borderRadius: 8, fontSize: 11 }}
                formatter={(v, name) => [
                  spec.y_format === 'inr' ? formatINR(toScalarNumber(v), true) : formatNumber(toScalarNumber(v), 2),
                  String(name ?? ''),
                ]}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              {spec.series.map((s) => (
                <Bar
                  key={s.data_key}
                  dataKey={s.data_key}
                  name={s.label}
                  fill={s.color}
                  radius={[4, 4, 0, 0]}
                  maxBarSize={48}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export default function AssistantPage() {
  const { filters, periodSummaryLabel } = useFilters();
  const { pushToast } = useToast();

  const statusFetcher = useCallback((s: AbortSignal) => fetchAssistantStatus(s), []);
  const suggFetcher = useCallback((s: AbortSignal) => fetchAssistantSuggestions(s), []);
  const statusQ = useApiQuery(statusFetcher);
  const suggQ = useApiQuery(suggFetcher);

  const nextSeqRef = useRef<number>(2);
  const [sessions, setSessions] = useState<ConversationSession[]>([
    { id: 'session_1', title: 'Current Analysis', turns: [] },
  ]);
  const [activeSessionId, setActiveSessionId] = useState<string>('session_1');
  const [backendConvMap, setBackendConvMap] = useState<Record<string, string>>({});
  const [inputText, setInputText] = useState<string>('');
  const [sending, setSending] = useState<boolean>(false);
  const [expandedSql, setExpandedSql] = useState<Record<string, boolean>>({});

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) ?? sessions[0],
    [sessions, activeSessionId],
  );

  const groupedSuggestions = useMemo(() => {
    const map = new Map<string, AssistantSuggestionItem[]>();
    for (const item of suggQ.data ?? []) {
      const list = map.get(item.category) ?? [];
      list.push(item);
      map.set(item.category, list);
    }
    return Array.from(map.entries());
  }, [suggQ.data]);

  const startNewConversation = () => {
    const nextId = `session_${nextSeqRef.current++}`;
    setSessions((prev) => [{ id: nextId, title: `Conversation ${prev.length + 1}`, turns: [] }, ...prev]);
    setActiveSessionId(nextId);
  };

  const sendQuestion = async (questionText: string) => {
    const trimmed = questionText.trim();
    if (!trimmed || sending) return;

    const sessionId = activeSession.id;
    const userTurn: ChatTurn = { id: `u_${nextSeqRef.current++}`, role: 'user', text: trimmed };

    setSessions((prev) =>
      prev.map((s) =>
        s.id === sessionId
          ? {
              ...s,
              title: s.turns.length === 0 ? trimmed.slice(0, 38) : s.title,
              turns: [...s.turns, userTurn],
            }
          : s,
      ),
    );
    setInputText('');
    setSending(true);

    try {
      const resp = await postAssistantChat({
        message: trimmed,
        conversation_id: backendConvMap[sessionId] ?? null,
        active_filters: {
          city: filters.city || undefined,
          start_date: filters.startDate || undefined,
          end_date: filters.endDate || undefined,
          week: filters.week ? Number(filters.week) : undefined,
          hour_band: filters.hourBand || undefined,
          experiment_group: filters.experimentGroup || undefined,
        },
      });
      setBackendConvMap((prev) => ({ ...prev, [sessionId]: resp.conversation_id }));
      const aiTurn: ChatTurn = {
        id: `a_${nextSeqRef.current++}`,
        role: 'assistant',
        text: resp.answer,
        response: resp,
        feedback: null,
      };
      setSessions((prev) =>
        prev.map((s) => (s.id === sessionId ? { ...s, turns: [...s.turns, aiTurn] } : s)),
      );
    } catch (err) {
      pushToast(extractApiError(err), 'error');
    } finally {
      setSending(false);
    }
  };

  const handleFeedback = async (turnId: string, turnIdx: number, helpful: boolean) => {
    const convId = backendConvMap[activeSession.id] ?? activeSession.id;
    try {
      await postAssistantFeedback({
        conversation_id: convId,
        message_index: turnIdx,
        helpful,
      });
      setSessions((prev) =>
        prev.map((s) =>
          s.id === activeSession.id
            ? {
                ...s,
                turns: s.turns.map((t) =>
                  t.id === turnId ? { ...t, feedback: helpful ? 'helpful' : 'not_helpful' } : t,
                ),
              }
            : s,
        ),
      );
      pushToast('Feedback recorded', 'success');
    } catch (err) {
      pushToast(extractApiError(err), 'error');
    }
  };

  const handleCopy = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      pushToast(`Copied ${label}`, 'success');
    } catch {
      pushToast('Clipboard unavailable in this browser context', 'warning');
    }
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void sendQuestion(inputText);
    }
  };

  const providerStatus = statusQ.data?.provider_status;

  return (
    <div className="flex flex-col gap-5 lg:flex-row lg:items-start">
      {/* Left Sidebar Panel: Conversations, Provider Status & Suggestions */}
      <aside className="w-full shrink-0 space-y-4 lg:w-80">
        <Card className="p-4">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div className="text-xs font-semibold text-slate-200 uppercase">Conversations</div>
            <button
              type="button"
              onClick={startNewConversation}
              className="inline-flex items-center gap-1 rounded-lg border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 px-2.5 py-1 text-xs font-medium text-[#A99EFF] hover:bg-[#8B7CFF]/25"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" />
              New Chat
            </button>
          </div>
          <div className="space-y-1.5 max-h-40 overflow-y-auto">
            {sessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveSessionId(s.id)}
                className={`w-full truncate rounded-lg border px-2.5 py-1.5 text-left text-xs transition-colors ${
                  s.id === activeSession.id
                    ? 'border-[#8B7CFF]/50 bg-[#172238] text-white'
                    : 'border-transparent bg-[#0B1220] text-slate-400 hover:text-slate-200'
                }`}
              >
                {s.title}
              </button>
            ))}
          </div>
        </Card>

        {/* Honest Provider Status */}
        <Card className="p-4">
          <div className="flex items-center justify-between gap-2 mb-2">
            <span className="text-xs font-semibold text-slate-200 uppercase flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5 text-[#8B7CFF]" />
              AI Provider Status
            </span>
            <Badge tone={providerStatus?.available ? 'positive' : 'warning'}>
              {providerStatus?.available ? 'Model Connected' : 'Deterministic Mode'}
            </Badge>
          </div>
          <p className="text-[11px] leading-relaxed text-slate-400">
            {providerStatus?.available
              ? providerStatus.detail
              : 'External LLM disabled (AI_PROVIDER=none). Queries execute directly against verified warehouse metrics and SQL.'}
          </p>
          {statusQ.data && (
            <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] text-slate-400">
              <Badge tone="neutral">{statusQ.data.available_tools.length} Analytics Tools</Badge>
              <Badge tone="neutral">Source: {statusQ.data.analytics_source}</Badge>
            </div>
          )}
        </Card>

        {/* Suggested Questions */}
        <Card className="p-4">
          <div className="mb-3 text-xs font-semibold text-slate-200 uppercase">
            Suggested Questions
          </div>
          <div className="space-y-3 max-h-[360px] overflow-y-auto pr-1">
            {groupedSuggestions.map(([cat, items]) => (
              <div key={cat} className="space-y-1.5">
                <div className="text-[10px] font-semibold tracking-wide text-[#8B7CFF] uppercase">
                  {cat}
                </div>
                {items.map((item) => (
                  <button
                    key={item.question}
                    type="button"
                    disabled={sending}
                    onClick={() => void sendQuestion(item.question)}
                    className="w-full rounded-lg border border-[#243149] bg-[#0B1220] px-2.5 py-2 text-left text-xs text-slate-300 transition-colors hover:border-[#8B7CFF] hover:text-white disabled:opacity-50"
                  >
                    {item.question}
                  </button>
                ))}
              </div>
            ))}
          </div>
        </Card>
      </aside>

      {/* Main Conversational Analytics Area */}
      <div className="flex min-w-0 flex-1 flex-col rounded-xl border border-[#243149] bg-[#111A2B]">
        {/* Header Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#243149] px-5 py-3.5">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#8B7CFF]/40 bg-[#8B7CFF]/15 text-[#8B7CFF]">
              <Bot className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-100">Ask Zippto</div>
              <div className="text-[11px] text-slate-400">
                Ask questions about orders, profitability, and customers · Scope: {filters.city || 'All Cities'} ({periodSummaryLabel})
              </div>
            </div>
          </div>
          <Badge tone="positive">
            <ShieldCheck className="h-3 w-3" />
            Verified Warehouse Metrics
          </Badge>
        </div>

        {/* Messages Feed */}
        <div className="flex-1 space-y-5 p-5 min-h-[460px] max-h-[68vh] overflow-y-auto">
          {activeSession.turns.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <Bot className="h-10 w-10 text-[#8B7CFF]" />
              <h2 className="mt-3 text-base font-semibold text-slate-100">
                Ask a question about Zippto Night Owl
              </h2>
              <p className="mt-1 max-w-lg text-xs text-slate-400">
                Answers are computed directly from verified warehouse records with source queries, charts, and explicit assumptions.
              </p>
            </div>
          ) : (
            activeSession.turns.map((turn, idx) => {
              if (turn.role === 'user') {
                return (
                  <div key={turn.id} className="flex justify-end">
                    <div className="max-w-2xl rounded-xl border border-[#8B7CFF]/40 bg-[#8B7CFF]/20 px-4 py-2.5 text-sm text-slate-100">
                      {turn.text}
                    </div>
                  </div>
                );
              }

              const resp = turn.response;
              const typeMeta = resp ? ANSWER_TYPE_META[resp.answer_type] : ANSWER_TYPE_META.observed;

              return (
                <div key={turn.id} className="space-y-3 rounded-xl border border-[#243149] bg-[#0B1220] p-4">
                  {/* Top Badges */}
                  {resp && (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone={typeMeta.tone}>{typeMeta.label}</Badge>
                        {resp.executed_tools.map((t) => (
                          <Badge key={t} tone="neutral">
                            <Wrench className="h-2.5 w-2.5" />
                            {t}
                          </Badge>
                        ))}
                        <Badge tone="neutral">{resp.provider_mode}</Badge>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleCopy(turn.text, 'answer')}
                          className="inline-flex items-center gap-1 rounded border border-[#243149] bg-[#111A2B] px-2 py-1 text-[11px] text-slate-300 hover:border-[#8B7CFF] hover:text-white"
                          aria-label="Copy answer"
                        >
                          <Copy className="h-3 w-3" />
                          Copy
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn.id, idx, true)}
                          className={`rounded border p-1 ${
                            turn.feedback === 'helpful'
                              ? 'border-[#22C55E] bg-[#22C55E]/20 text-[#22C55E]'
                              : 'border-[#243149] bg-[#111A2B] text-slate-400 hover:text-white'
                          }`}
                          aria-label="Mark answer helpful"
                        >
                          <ThumbsUp className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleFeedback(turn.id, idx, false)}
                          className={`rounded border p-1 ${
                            turn.feedback === 'not_helpful'
                              ? 'border-[#F87171] bg-[#F87171]/20 text-[#F87171]'
                              : 'border-[#243149] bg-[#111A2B] text-slate-400 hover:text-white'
                          }`}
                          aria-label="Mark answer not helpful"
                        >
                          <ThumbsDown className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Narrative Answer (strictly escaped React JSX rendering, no raw HTML injection) */}
                  <div className="space-y-1 text-xs text-slate-200">
                    {renderInlineMarkdown(turn.text)}
                  </div>

                  {/* Metric Pills */}
                  {resp && resp.metrics.length > 0 && (
                    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                      {resp.metrics.map((m) => (
                        <div key={m.label} className="rounded-lg border border-[#243149] bg-[#111A2B] p-2.5">
                          <div className="text-[10px] text-slate-400 uppercase">{m.label}</div>
                          <div className="mt-0.5 text-sm font-semibold text-slate-100 tabular-nums">
                            {m.value}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Charts & Tables */}
                  {resp && resp.charts.length > 0 && (
                    <div className="space-y-3">
                      {resp.charts.map((chart) => (
                        <AssistantChartRenderer key={chart.chart_id} spec={chart} />
                      ))}
                    </div>
                  )}

                  {/* Evidence Citations & SQL Viewer */}
                  {resp && resp.evidence.length > 0 && (
                    <div className="space-y-2 border-t border-[#243149] pt-2.5">
                      <div className="text-[11px] font-semibold text-slate-300 uppercase">
                        Evidence &amp; Source Citations
                      </div>
                      {resp.evidence.map((ev, eIdx) => {
                        const sqlKey = `${turn.id}_${eIdx}`;
                        const sqlOpen = Boolean(expandedSql[sqlKey]);
                        return (
                          <div key={sqlKey} className="rounded-lg border border-[#243149] bg-[#111A2B] p-2.5 text-[11px] text-slate-300">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <span className="font-semibold text-[#A99EFF]">{ev.metric_or_query_id}</span> ·{' '}
                                <span>{ev.source_name}</span> · Period: <span>{ev.reporting_period}</span> ·{' '}
                                <span>{ev.data_source}</span> ({ev.verification_status})
                              </div>
                              {ev.sql_query && (
                                <div className="flex items-center gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setExpandedSql((prev) => ({ ...prev, [sqlKey]: !prev[sqlKey] }))
                                    }
                                    className="inline-flex items-center gap-1 rounded border border-[#243149] bg-[#0B1220] px-2 py-0.5 text-[10px] text-slate-300 hover:text-white"
                                  >
                                    {sqlOpen ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
                                    {sqlOpen ? 'Hide SQL' : 'Inspect SQL'}
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => void handleCopy(ev.sql_query ?? '', 'SQL query')}
                                    className="inline-flex items-center gap-1 rounded border border-[#243149] bg-[#0B1220] px-2 py-0.5 text-[10px] text-slate-300 hover:text-white"
                                  >
                                    <Copy className="h-3 w-3" />
                                    Copy SQL
                                  </button>
                                </div>
                              )}
                            </div>
                            {sqlOpen && ev.sql_query && (
                              <pre className="mt-2 overflow-x-auto rounded border border-[#243149] bg-[#080D19] p-2.5 font-mono text-[11px] text-slate-300">
                                {ev.sql_query}
                              </pre>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Assumptions & Limitations */}
                  {resp && (resp.assumptions.length > 0 || resp.limitations.length > 0) && (
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-[11px] text-slate-400">
                      {resp.assumptions.length > 0 && (
                        <div className="rounded border border-[#243149] bg-[#111A2B] p-2.5">
                          <div className="font-semibold text-slate-300 mb-1">Assumptions</div>
                          <ul className="list-disc pl-4 space-y-0.5">
                            {resp.assumptions.map((a) => (
                              <li key={a}>{a}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {resp.limitations.length > 0 && (
                        <div className="rounded border border-[#243149] bg-[#111A2B] p-2.5">
                          <div className="font-semibold text-slate-300 mb-1">Limitations</div>
                          <ul className="list-disc pl-4 space-y-0.5">
                            {resp.limitations.map((l) => (
                              <li key={l}>{l}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}

          {sending && (
            <div className="rounded-xl border border-[#243149] bg-[#0B1220] p-4 text-xs text-slate-400 animate-pulse">
              Calculating response from warehouse records...
            </div>
          )}
        </div>

        {/* Bottom Input Area */}
        <div className="border-t border-[#243149] p-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
            <textarea
              rows={2}
              aria-label="Ask a business question"
              placeholder="Ask about unit economics, Hyderabad losses, A/B lift, customer overlap, scenarios (e.g., rider costs +10%), or Question 8 SQL..."
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={onKeyDown}
              className="flex-1 resize-none rounded-lg border border-[#243149] bg-[#0B1220] px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:border-[#8B7CFF] focus:outline-none"
            />
            <button
              type="button"
              disabled={sending || !inputText.trim()}
              onClick={() => void sendQuestion(inputText)}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#8B7CFF] px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#7A6AF5] disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" />
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
