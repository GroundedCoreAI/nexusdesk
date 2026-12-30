import { scopedHeaders } from '../api/consoleScope';
import { RunOverview } from './RunOverview';
import { StatusLabel } from './StatusLabel';
import { t, dateTime, errorText } from '../../i18n/index';
import { message, Typography } from 'antd';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { api, token } from '../api/client';
export const AccessContext = createContext({ admin: false, operator: false, permissions: [] as readonly string[] });

// Toasts are raised through one holder mounted at the app root, so callers that
// are not React components (useAction's run, for example) can raise them too.
let toastApi: ReturnType<typeof message.useMessage>[0] | null = null;

/** Mount once inside the Ant Design App; enables toasts for non-component callers. */
export function ToastHolder() {
    const [api, holder] = message.useMessage();
    useEffect(() => { toastApi = api; return () => { toastApi = null; }; }, [api]);
    return holder;
}

export const toast = {
    success: (text: string) => { toastApi?.success(text); },
    error: (text: string) => { toastApi?.error(text); },
};
export function useAccess() { return useContext(AccessContext); }
export function useResource<T>(path: string | null, interval = 0) {
    const [data, setData] = useState<T | null>(null);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);
    const [revision, setRevision] = useState(0);
    const refresh = useCallback(() => setRevision(v => v + 1), []);
    useEffect(() => {
        if (!path) {
            setError('');
            setLoading(false);
            setData(null);
            return;
        }
        const controller = new AbortController();
        let timer: ReturnType<typeof setTimeout>;
        setData(null);
        setError('');
        setLoading(true);
        const load = async () => {
            try {
                const value = await api<T>(path, { signal: controller.signal });
                if (!controller.signal.aborted) {
                    setData(value);
                    setError('');
                }
            }
            catch (e) {
                if (!controller.signal.aborted)
                    setError(e instanceof Error ? e.message : t("加载失败"));
            }
            finally {
                if (!controller.signal.aborted) {
                    setLoading(false);
                    if (interval)
                        timer = setTimeout(load, interval);
                }
            }
        };
        void load();
        return () => { controller.abort(); clearTimeout(timer); };
    }, [path, interval, revision]);
    return { data, error, loading, refresh };
}
export function useAction() {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const guard = useRef(false);
    async function run(action: () => Promise<void>, message = t("已保存")) {
        if (guard.current)
            return;
        guard.current = true;
        setBusy(true);
        setError('');
        try {
            await action();
            // 成功只走全局 Message：内联成功条会长期占住页面顶部一整行，
            // 和几秒后自动消失的 toast 表达的是同一件事。空 message 表示调用方
            // 自己汇报结果（如导入明细），此时保持安静。
            if (message)
                toast.success(message);
        }
        catch (e) {
            const raw = e instanceof Error ? e.message : t("操作失败");
            setError(raw);
            toast.error(errorText(raw));
        }
        finally {
            guard.current = false;
            setBusy(false);
        }
    }
    function clear() { if (!guard.current) {
        setError('');
    } }
    return { busy, error, run, clear };
}
export function Alert({ error, inlineNotice }: {
    error?: string;
    /** 成功提示默认走全局 Message；只有需要常驻的明细（如导入结果）才传这里。 */
    inlineNotice?: string;
}) {
    return <>{error && <p role="alert" className="alert error">{errorText(error)}</p>}{inlineNotice && <p role="status" className="alert success">{inlineNotice}</p>}</>;
}
export function Empty({ children = t("暂无记录") }: {
    children?: ReactNode;
}) { return <p className="empty">{children}</p>; }
export function Badge({ value }: {
    value: string;
}) {
    const labels: Record<string, string> = { bot: t("自动服务"), waiting: t("等待接管"), human: t("人工服务"), closed: t("已关闭"), queued: t("排队中"), running: t("执行中"), completed: t("已完成"), failed: t("失败"), cancelled: t("已取消"), active: t("处理中"), resolved: t("已解决"), open: t("待处理"), in_progress: t("处理中"), waiting_customer: t("待客户补充"), pending: t("待确认"), confirmed: t("已确认"), rejected: t("已拒绝"), mvp: t("基础可用"), partial: t("部分实现"), planned: t("待实现"), passed: t("通过"), needs_review: t("待复核"), error: t("评分/执行错误") };
    return <StatusLabel status={value}>{labels[value] || value}</StatusLabel>;
}
export function Panel({ title, children, action }: {
    title: string;
    children: ReactNode;
    action?: ReactNode;
}) { return <section className="panel ui-card-surface"><div className="panel-heading"><h2>{title}</h2>{action}</div>{children}</section>; }
export function Field({ label, children }: {
    label: string;
    children: ReactNode;
}) { return <label className="field"><span>{label}</span>{children}</label>; }
export function time(value: string) { return dateTime(value); }
interface StreamEvent {
    id: number;
    type: string;
    data: Record<string, unknown>;
}
export interface RunRound {
    round: number;
    text: string;
    reasoning: string;
    /** Set once model.completed for this round arrives; >0 means the round only produced tool calls. */
    toolCalls?: number;
    /** Model call duration for this round, from model.completed. */
    durationMs?: number;
    /** Time from the round's model.started to its first visible character. */
    firstTokenMs?: number | null;
    tokens?: number;
}
/** A tool call, summarised from tool.started/tool.completed for the trace view. */
export interface RunTool {
    callId: string;
    name: string;
    ok?: boolean;
    error?: string | null;
    durationMs?: number;
}
/** One hit inside a knowledge.retrieved payload. */
export interface RunKnowledgeSource {
    kb_id?: string;
    page_id?: string;
    page_version?: number;
    strategy?: string;
    retrieval?: 'wiki' | 'rag';
    document_id?: string;
    title?: string;
    version?: number;
    chunk_id?: string;
    /** RRF fusion score (1/(60+rank) per channel), not a similarity. */
    score?: number | null;
    channels?: string[] | null;
    scores?: Record<string, number | null> | null;
    rerank_score?: number | null;
    excerpt?: string;
}
export interface RunKnowledgeRetrieval {
    routes?: {kb_id:string;strategy:string;wiki:boolean;rag:boolean}[];
    query?: string;
    sources?: RunKnowledgeSource[];
    /** Wall time of the enclosing knowledge_search tool call. */
    duration_ms?: number | null;
    /** Share of that time spent in the embedding call. */
    embedding_ms?: number | null;
    /** Vector query + fusion, i.e. the remainder after embedding. */
    search_ms?: number | null;
    result_chars?: number | null;
    /** Milliseconds from run start, so the caller can order steps by time. */
    offset_ms?: number | null;
}
/**
 * Subscribe to a run's event stream. Durable events come from the log and carry a
 * seq cursor; token deltas arrive live and are transient, so they are accumulated
 * per round and never advance the cursor.
 */
export function useRunStream(runId: string | null, workspace?: string) {
    const [events, setEvents] = useState<StreamEvent[]>([]);
    const [rounds, setRounds] = useState<RunRound[]>([]);
    const [tools, setTools] = useState<RunTool[]>([]);
    const [error, setError] = useState('');
    const [finished, setFinished] = useState(false);
    // Deltas are accumulated here and revealed on a timer. Rendering straight from
    // the stream would paint them in whatever lumps arrive: the reader drains every
    // buffered chunk inside one macrotask, and React batches those updates into a
    // single render, so a burst of token frames lands as one jump of text.
    const target = useRef<RunRound[]>([]);
    useEffect(() => {
        const timer = setInterval(() => {
            setRounds(prev => {
                const rows = target.current;
                if (!rows.length)
                    return prev;
                let changed = false;
                const next = rows.map((row, i) => {
                    const shown = prev[i];
                    const same = shown && shown.round === row.round;
                    const shownText = same ? shown.text.length : 0;
                    const shownReason = same ? shown.reasoning.length : 0;
                    // Reveal a few characters per tick so the answer looks typed, but
                    // catch up proportionally when a burst left a large backlog.
                    const take = (have: number, want: number) => {
                        const backlog = want - have;
                        if (backlog <= 0)
                            return 0;
                        return Math.min(backlog, Math.max(4, Math.ceil(backlog / 8)));
                    };
                    const text = take(shownText, row.text.length) ? row.text.slice(0, shownText + take(shownText, row.text.length)) : row.text;
                    const reasoning = take(shownReason, row.reasoning.length) ? row.reasoning.slice(0, shownReason + take(shownReason, row.reasoning.length)) : row.reasoning;
                    if (!same || text !== shown.text || reasoning !== shown.reasoning || row.toolCalls !== shown.toolCalls || row.durationMs !== shown.durationMs)
                        changed = true;
                    return { round: row.round, text, reasoning, toolCalls: row.toolCalls, durationMs: row.durationMs, firstTokenMs: row.firstTokenMs, tokens: row.tokens };
                });
                return changed ? next : prev;
            });
        }, 20);
        return () => clearInterval(timer);
    }, []);
    useEffect(() => {
        target.current = [];
        setEvents([]);
        setRounds([]);
        setTools([]);
        setError('');
        setFinished(false);
        if (!runId)
            return;
        const controller = new AbortController();
        let cursor = 0;
        let timer: ReturnType<typeof setTimeout>;
        async function connect() {
            try {
                const response = await fetch(`/api/v1/runs/${runId}/events?after=${cursor}`, { signal: controller.signal,
                    headers: scopedHeaders({
                        ...(token() ? { Authorization: `Bearer ${token()}` } : {}),
                        ...(workspace ? { 'X-Workspace-ID': workspace } : {}),
                    }) });
                if (!response.ok || !response.body)
                    throw new Error(t("事件流连接失败：{{v0}}", { v0: response.status }));
                setError('');
                const reader = response.body.getReader();
                const decoder = new TextDecoder();
                let buffer = '';
                let done = false;
                while (true) {
                    const { done: end, value } = await reader.read();
                    if (end)
                        break;
                    buffer += decoder.decode(value, { stream: true });
                    let boundary: number;
                    while ((boundary = buffer.indexOf('\n\n')) >= 0) {
                        const block = buffer.slice(0, boundary);
                        buffer = buffer.slice(boundary + 2);
                        const lines = block.split('\n');
                        const id = Number(lines.find(l => l.startsWith('id: '))?.slice(4));
                        const kind = lines.find(l => l.startsWith('event: '))?.slice(7);
                        const data = lines.find(l => l.startsWith('data: '))?.slice(6);
                        if (kind === 'model.delta' && data) {
                            const p = JSON.parse(data) as { round?: number; text?: string; reasoning?: string };
                            const round = p.round ?? 0;
                            const rows = target.current;
                            const i = rows.findIndex(r => r.round === round);
                            if (i >= 0)
                                target.current[i] = { ...rows[i], text: rows[i].text + (p.text || ''), reasoning: rows[i].reasoning + (p.reasoning || '') };
                            else
                                target.current = [...rows, { round, text: p.text || '', reasoning: p.reasoning || '' }];
                            continue;
                        }
                        if (kind && data && id > cursor) {
                            cursor = id;
                            const parsed = JSON.parse(data) as Record<string, unknown>;
                            setEvents(old => [...old, { id, type: kind, data: parsed }].slice(-150));
                            if (kind === 'model.completed') {
                                const p = parsed as {
                                    round?: number;
                                    tool_calls?: number;
                                    duration_ms?: number;
                                    first_token_ms?: number | null;
                                    usage?: { total_tokens?: number };
                                };
                                if (typeof p.round === 'number') {
                                    // A finished run has no deltas, so nothing created its
                                    // rounds yet: the durable boundary has to do it, or the
                                    // trace would show no rounds at all for a past run.
                                    const rows = target.current;
                                    const patch = { toolCalls: p.tool_calls ?? 0, durationMs: p.duration_ms, firstTokenMs: p.first_token_ms, tokens: p.usage?.total_tokens };
                                    target.current = (rows.some(r => r.round === p.round)
                                        ? rows.map(r => (r.round === p.round ? { ...r, ...patch } : r))
                                        : [...rows, { round: p.round, text: '', reasoning: '', ...patch }]).sort((a, b) => a.round - b.round);
                                }
                            }
                            if (kind === 'tool.completed') {
                                const p = parsed as { name?: string; call_id?: string; ok?: boolean; error?: string | null; duration_ms?: number };
                                setTools(old => [...old, { callId: p.call_id || '', name: p.name || '', ok: p.ok, error: p.error, durationMs: p.duration_ms }]);
                            }
                        }
                        if (kind && ['run.completed', 'run.failed', 'run.cancelled'].includes(kind))
                            done = true;
                    }
                }
                if (done)
                    setFinished(true);
                else if (!controller.signal.aborted)
                    timer = setTimeout(connect, 1500);
            }
            catch (e) {
                if (!controller.signal.aborted) {
                    setError(e instanceof Error ? e.message : t("事件流中断"));
                    timer = setTimeout(connect, 3000);
                }
            }
        }
        void connect();
        return () => { controller.abort(); clearTimeout(timer); };
    }, [runId, workspace]);
    return { events, rounds, tools, error, finished };
}
/**
 * The round a reader should watch: the newest one that did not end in tool calls.
 * While the loop is still running, rounds with no model.completed yet are candidates.
 */
export function answerRound(rounds: RunRound[]): RunRound | null {
    const settled = rounds.filter(r => r.toolCalls === 0);
    if (settled.length)
        return settled[settled.length - 1];
    const streaming = rounds.filter(r => r.toolCalls === undefined);
    if (streaming.length)
        return streaming[streaming.length - 1];
    // Between rounds (a tool call is running, or the next round has not started):
    // keep the last text on screen rather than blanking the bubble.
    return rounds[rounds.length - 1] || null;
}
/**
 * Same rule as answerRound, for callers that fold rounds into a map instead of
 * state. Rounds must be marked, never deleted: deltas arrive over a transient
 * channel while round boundaries arrive through the event log, so a late delta
 * can land after its round completed and must not resurrect a discarded round.
 */
export function roundAnswer(rows: { text: string; toolCalls?: number }[]): string {
    const settled = rows.filter(r => r.toolCalls === 0);
    if (settled.length)
        return settled[settled.length - 1].text;
    const streaming = rows.filter(r => r.toolCalls === undefined);
    if (streaming.length)
        return streaming[streaming.length - 1].text;
    // No answer yet and no round producing text: stay empty rather than leaving a
    // discarded round's text on screen, which the public API must not expose.
    return '';
}
/**
 * Reveals text gradually. Feed it the newest target; it returns the slice to render.
 *
 * Rendering straight from the network would paint whatever lumps arrive: a reader
 * drains every already buffered chunk inside one macrotask, and React batches those
 * updates into a single render, so a burst of token frames lands as one jump. The
 * first characters still appear on the next tick.
 */
export function usePacedText(): [string, (value: string) => void] {
    const target = useRef('');
    const [shown, setShown] = useState('');
    useEffect(() => {
        const timer = setInterval(() => {
            setShown(prev => {
                const want = target.current;
                if (prev === want)
                    return prev;
                // The text was replaced rather than extended (a round gave way to the
                // answer): restart so the new text is revealed from its own beginning.
                if (!want.startsWith(prev))
                    return '';
                const backlog = want.length - prev.length;
                return want.slice(0, prev.length + Math.max(4, Math.ceil(backlog / 8)));
            });
        }, 20);
        return () => clearInterval(timer);
    }, []);
    return [shown, useCallback((value: string) => { target.current = value; }, [])];
}
/** Seconds with two decimals, or an em dash when the value was never measured. */
function seconds(ms?: number | null): string {
    return ms == null ? '\u2014' : `${(ms / 1000).toFixed(2)}s`;
}
/** Four decimals for fusion scores (0.0328) and three for similarities (0.612). */
function score(value?: number | null): string {
    if (value == null)
        return '\u2014';
    return Math.abs(value) >= 0.1 ? value.toFixed(3) : value.toFixed(4);
}
function channelLabel(channel: string): string {
    if (channel === 'vector')
        return t("向量");
    if (channel === 'keyword')
        return t("关键词");
    return channel;
}
/** One block per retrieval call: what was asked, which chunks answered, how they scored. */
export function KnowledgeRecall({ items }: {
    items: RunKnowledgeRetrieval[];
}) {
    return <>{items.map((item, i) => <div key={`recall-${i}`} className="trace-recall"><div className="trace-recall-head"><strong>{t("知识召回")}</strong><span className="mono">{item.query}</span><span className="muted">{t("{{v0}} 条", { v0: item.sources?.length ?? 0 })}</span></div>
    {item.routes?.map(route=><div key={route.kb_id} className="trace-recall-meta">
        <span className="badge">{route.strategy==='hybrid'?t('wiki.agentHybrid'):route.strategy==='wiki_fallback'&&route.rag?t('wiki.agentFallbackLabel'):route.wiki?t('wiki.name'):t('wiki.rag')}</span>
        <span className="mono muted">{route.kb_id}</span>
    </div>)}
    {item.routes && item.duration_ms!=null && <small className="mono muted">{seconds(item.duration_ms)}</small>}
    {!item.sources?.length && <small className="muted">{t("本次检索没有命中任何片段")}</small>}
    {(item.sources ?? []).map((source, j) => <div key={`${source.chunk_id}-${j}`} className="trace-recall-hit"><div className="trace-recall-meta"><span className="trace-recall-rank">{j + 1}</span><strong>{source.title || source.document_id || t("未命名文档")}</strong>
    {source.retrieval && <span className="badge">{source.strategy==='hybrid'?t('wiki.agentHybrid')+' · ':''}{source.retrieval==='wiki'?t('wiki.name'):source.strategy==='wiki_fallback'?t('wiki.agentFallbackLabel'):t('wiki.rag')}</span>}
    {source.page_id && <span className="mono muted">{source.page_id} · v{source.page_version}</span>}
{source.version != null && <span className="mono muted">v{source.version}</span>}{(source.channels ?? []).map(channel => <span key={channel} className="badge">{channelLabel(channel)}</span>)}{source.rerank_score != null && <span className="mono muted">{t("重排 {{v0}}", { v0: score(source.rerank_score) })}</span>}{source.score!=null&&<span className="mono muted" title={t("融合分是各通道排名的 RRF 分值，不是相似度；看下方通道分判断相关性。")}>{t("融合 {{v0}}", { v0: score(source.score) })}</span>}</div>
    {source.scores && <div className="mono muted trace-recall-scores">{(source.channels ?? Object.keys(source.scores)).map(channel => `${channelLabel(channel)} ${score(source.scores?.[channel])}`).join(' · ')}</div>}
    <p className="trace-recall-text">{source.excerpt || t("（无摘录）")}</p></div>)}
    </div>)}</>;
}
export function Trace({ runId }: {
    runId: string | null;
}) {
    return <RunTrace key={runId} runId={runId}/>;
}

function SystemPrompt({ runId }: { runId: string }) {
    const [open, setOpen] = useState(false);
    const { data, error, loading } = useResource<{ prompt: string | null }>(
        open ? '/runs/' + encodeURIComponent(runId) + '/system-prompt' : null,
    );
    return <details className="run-system-prompt" onToggle={event => setOpen(event.currentTarget.open)}>
        <summary>{t('runDetail.actualPrompt')}</summary>
        {open && (error ? <Alert error={error}/> : loading || !data ? t('managed.loading') :
            data.prompt ? <Typography.Paragraph copyable={{ text: data.prompt }}>
                {data.prompt}
            </Typography.Paragraph> : t('runDetail.noPrompt'))}
    </details>;
}

function RunTrace({runId}:{runId:string|null}) {
    const { permissions } = useAccess();
    const { events, rounds, tools, error, finished } = useRunStream(runId);
    const [filter,setFilter]=useState('');
    if (!runId)
        return <Empty>{t("选择一次运行查看事件")}</Empty>;
    // Retrieval evidence is the point of tracing a RAG run; the raw event log buries
    // it behind two clicks, so the hits are also rendered as their own block.
    const retrievals = events.flatMap(event => event.type === 'knowledge.retrieved' ? [event.data as RunKnowledgeRetrieval] : []);
    const modelMs = rounds.reduce((sum, r) => sum + (r.durationMs || 0), 0);
    const toolMs = tools.reduce((sum, x) => sum + (x.durationMs || 0), 0);
    const tokens = rounds.reduce((sum, r) => sum + (r.tokens || 0), 0);
    return <div className="trace"><RunOverview key={runId} id={runId} events={events} finished={finished}/>
    {permissions.includes('agent.manage') && <SystemPrompt runId={runId}/>}
    <Alert error={error}/>
    {(rounds.length > 0 || tools.length > 0) && <div className="trace-summary"><div className="trace-totals"><span>{t("共 {{v0}} 轮", { v0: rounds.length })}</span><span className="mono">{t("模型 {{v0}}", { v0: seconds(modelMs) })}</span><span className="mono">{t("工具 {{v0}}", { v0: seconds(toolMs) })}</span>{tokens > 0 && <span className="mono">{tokens.toLocaleString()} tokens</span>}</div>
    {rounds.map(r => <div key={r.round} className={`trace-verdict ${r.toolCalls ? 'is-preamble' : 'is-answer'}`}><strong>{t("第 {{v0}} 轮", { v0: r.round })}</strong><Badge value={r.toolCalls ? t("过程") : t("最终回答")}/><span className="mono muted">{seconds(r.durationMs)}</span>{r.firstTokenMs != null && <span className="mono muted">{t("首字 {{v0}}", { v0: `${r.firstTokenMs}ms` })}</span>}{r.toolCalls ? <span className="muted">{t("调用 {{v0}} 个工具", { v0: r.toolCalls })}</span> : null}{r.tokens ? <span className="mono muted">{r.tokens.toLocaleString()} tokens</span> : null}</div>)}
    {tools.map((x, i) => <div key={`${x.callId}-${i}`} className="trace-verdict"><Badge value={x.ok ? t("成功") : t("失败")}/><span className="mono">{x.name}</span><span className="mono muted">{seconds(x.durationMs)}</span>{x.error && <small className="error-text">{x.error}</small>}</div>)}
    </div>}
    {retrievals.length > 0 && <KnowledgeRecall items={retrievals}/>}
    {rounds.map(r => <div key={r.round} className="trace-round"><small className="mono muted">{t("第 {{v0}} 轮", { v0: r.round })}{r.toolCalls ? t("（过程）") : ''}</small>{r.reasoning ? <details open><summary>{t("思维链")}</summary><pre className="mono">{r.reasoning}</pre></details> : null}{r.text ? <pre className="mono">{r.text}</pre> : null}</div>)}
    {events.length > 0 && <details className="trace-raw"><summary>{t("原始事件（{{v0}}）", { v0: events.length })}</summary><input type="search" aria-label={t('搜索')} placeholder={t('搜索')} value={filter} onChange={e=>setFilter(e.target.value)}/>{events.filter(e=>e.type.toLowerCase().includes(filter.trim().toLowerCase())).map(event => <details key={event.id}><summary><span className="mono">{String(event.id).padStart(2, '0')}</span> {event.type}</summary><pre>{JSON.stringify(event.data, null, 2)}</pre></details>)}</details>}
    {events.length === 0 && rounds.length === 0 && <Empty>{t("等待执行事件\u2026")}</Empty>}</div>;
}
