import { SearchField } from '../../shared/components/SearchField';
import { errorText, t } from '../../i18n/index';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Avatar, Button, Empty, Input, Modal, Pagination, Select, Space, Spin, Table, Tag } from 'antd';
import { PlusOutlined, RobotOutlined, SendOutlined, ToolOutlined } from '@ant-design/icons';
import { api, post, type Agent, type Conversation, type ConversationDetail, type Message, type Run } from '../../shared/api/client';
import { Alert, Badge, answerRound, time, Trace, useAccess, useAction, useResource, useRunStream } from '../../shared/components/ui';
import { useAvatarUrl } from '../../shared/components/AvatarImage';
import { type PageResult } from './AgentsPage';
function Messages({ detail, follow = false, pending = '', reasoning = '', liveRunId = '', onTrace }: {
    detail: ConversationDetail;
    follow?: boolean;
    pending?: string;
    reasoning?: string;
    liveRunId?: string;
    onTrace: (runId: string) => void;
}) {
    const [older, setOlder] = useState<Message[]>([]);
    const [more, setMore] = useState(true);
    const action = useAction();
    const bottom = useRef<HTMLDivElement>(null);
    const scroller = useRef<HTMLDivElement>(null);
    const messages = [...new Map([...older, ...detail.messages].map(m => [m.seq, m])).values()].sort((a, b) => a.seq - b.seq);
    useEffect(() => { if (follow)
        bottom.current?.scrollIntoView({ block: 'nearest' }); }, [detail.messages.at(-1)?.seq, pending, follow]);
    async function loadOlder() {
        const row = await api<{
            items: Message[];
            has_more: boolean;
        }>(`/conversations/${detail.id}/history${messages.length ? `?before=${messages[0].seq}` : ''}`);
        const height = scroller.current?.scrollHeight || 0;
        setOlder(old => [...row.items, ...old]);
        setMore(row.has_more);
        requestAnimationFrame(() => { if (scroller.current)
            scroller.current.scrollTop += scroller.current.scrollHeight - height; });
    }
    return <div className="agent-messages" ref={scroller}><Alert error={action.error}/>{more && messages.length > 0 && <Button className="agent-load-history" type="text" loading={action.busy} onClick={() => void action.run(loadOlder, '')}>{t("加载更早消息")}</Button>}{messages.length === 0 && !pending && <Empty description={t("暂无消息")}/>}{messages.map(message => <div key={message.id} className={`agent-message ${message.role}`}><div className="agent-message-meta">{{ user: t("用户"), assistant: 'Agent', human: t("人工客服"), system: t("系统") }[message.role]} · {time(message.created_at)}</div><div className="agent-message-bubble">{message.content}</div>{message.role === 'assistant' && message.run_id && <div className="agent-message-trace"><Button type="text" size="small" icon={<ToolOutlined aria-hidden/>} aria-label={t("查看运行轨迹")} title={t("查看运行轨迹")} onClick={() => onTrace(message.run_id || '')}/></div>}</div>)}{pending ? <div className="agent-message assistant"><div className="agent-message-meta">Agent · {t("正在生成回答\u2026")}</div>{reasoning ? <details open><summary>{t("思维链")}</summary><pre className="mono">{reasoning}</pre></details> : null}<div className="agent-message-bubble">{pending}</div>{liveRunId && <div className="agent-message-trace"><Button type="text" size="small" icon={<ToolOutlined aria-hidden/>} aria-label={t("查看运行轨迹")} title={t("查看运行轨迹")} onClick={() => onTrace(liveRunId)}/></div>}</div> : null}<div ref={bottom}/></div>;
}
export function AgentChat({ agent, previewAction, inlineTrace = false }: {
    agent: Agent | null; previewAction?: ReactNode; inlineTrace?: boolean;
}) {
    const [cid, setCid] = useState('');
    const [input, setInput] = useState('');
    const avatarSrc = useAvatarUrl(agent?.avatar_url);
    const [pendingRun, setPendingRun] = useState('');
    const [traceRun, setTraceRun] = useState('');
    const action = useAction();
    const { operator } = useAccess();
    const detail = useResource<ConversationDetail>(cid ? `/conversations/${cid}` : null, 1500);
    const active = detail.data?.runs.find(r => ['queued', 'running'].includes(r.status));
    const currentRun = detail.data?.runs[0];
    const available = !!agent?.published_version && !agent.archived && agent.work_enabled !== false && operator;
    useEffect(() => { if (pendingRun && detail.data?.runs.some(r => r.id === pendingRun && !['queued', 'running'].includes(r.status)))
        setPendingRun(''); }, [pendingRun, detail.data]);
    const busy = !!active || !!pendingRun;
    // Watch the in-flight run so the answer types out instead of appearing at once.
    // Once the run settles the polled message carries the same text, so the live
    // bubble steps aside in the same refresh and nothing is duplicated.
    const stream = useRunStream(busy ? (active?.id || pendingRun) : null);
    const live = answerRound(stream.rounds);
    const canSend = available && !action.busy && !busy && !detail.loading && !detail.error && (!detail.data || detail.data.mode === 'bot');
    async function send() {
        let conversationId = cid;
        if (!conversationId) {
            const created = await post<Conversation>('/conversations', { external_id: `playground-${crypto.randomUUID()}`, agent_id: agent!.id, source: 'playground' });
            conversationId = created.id;
            setCid(created.id);
        }
        const response = await post<{
            run: {
                id: string;
            } | null;
        }>(`/conversations/${conversationId}/messages`, { content: input.trim() });
        setPendingRun(response.run?.id || '');
        setInput('');
        detail.refresh();
    }
    return <div className={inlineTrace ? "employee-test-chat" : "employee-test-chat is-single"}><div className="agent-chat"><div className="agent-chat-heading"><div><strong><RobotOutlined />{t("调试与预览")}</strong><p>{agent?.work_enabled === false ? t('employeeProfile.disabled') : agent?.published_version ? t("当前使用发布版本 v{{v0}} \u00B7 草稿修改不影响本次试聊", { v0: agent.published_version }) : t("发布后即可开始试聊")}</p></div><Space wrap>{previewAction}<Button type="text" icon={<PlusOutlined aria-hidden/>} disabled={busy || action.busy} onClick={() => { setCid(''); setPendingRun(''); setInput(''); setTraceRun(''); action.clear(); }}>{t("新会话")}</Button></Space></div>
    <Alert error={action.error.includes('agent_model_required') ? t("已发布版本尚未配置模型，请在 Agent 配置中选择模型方案并重新发布。") : action.error || detail.error}/>{detail.error && <Button onClick={detail.refresh}>{t("重试加载")}</Button>}
    {!cid ? <div className="agent-chat-welcome"><Avatar size={72} shape="square" src={avatarSrc} icon={avatarSrc ? undefined : <RobotOutlined aria-hidden/>}/><h2>{agent?.name || t("你的 Agent")}</h2><p>{t("从一个问题开始，看看 Agent 如何回应。")}</p><div className="agent-chat-suggestions">{[t("介绍一下你能做什么"), t("我需要你的帮助")].map(text => <Button key={text} disabled={!available} onClick={() => setInput(text)}>{text}<span aria-hidden>↗</span></Button>)}</div></div> : detail.data ? <Messages key={cid} detail={detail.data} follow pending={live?.text || ''} reasoning={live?.reasoning || ''} liveRunId={active?.id || pendingRun} onTrace={setTraceRun}/> : <div className="agent-chat-welcome"><Spin /></div>}
    {busy && <div className="agent-run-state"><Space><Spin size="small"/><span>{active?.status === 'queued' ? t("正在排队\u2026") : t("正在生成回答\u2026")}</span></Space><Button type="text" disabled={action.busy} onClick={() => void action.run(async () => { await post(`/runs/${active?.id || pendingRun}/cancel`); detail.refresh(); }, '')}>{t("停止生成")}</Button></div>}
    {currentRun?.status === 'failed' && <Alert error={t("运行失败：{{v0}}", { v0: currentRun.error_code ? errorText(currentRun.error_code) : t("请重试") })}/>}{currentRun?.status === 'cancelled' && <p className="agent-muted">{t("本次运行已取消")}</p>}
    {detail.data?.actions.filter(a => a.status === 'pending').map(a => <div className="agent-pending-action" key={a.id}><strong>{t("待确认工单：")}{a.payload.title}</strong><p>{a.payload.description}</p><Space><Button disabled={!operator || busy || action.busy} onClick={() => void action.run(async () => { await post(`/actions/${a.id}/decision`, { approve: true }); detail.refresh(); }, '')}>{t("确认创建")}</Button><Button disabled={!operator || busy || action.busy} onClick={() => void action.run(async () => { await post(`/actions/${a.id}/decision`, { approve: false }); detail.refresh(); }, '')}>{t("拒绝")}</Button></Space></div>)}
    {detail.data && detail.data.mode !== 'bot' && <p className="agent-chat-note">{t("当前会话为「")}<Badge value={detail.data.mode}/>{t("」，请在会话工作台继续处理，或新建试聊。")}</p>}
    <form className="agent-composer" onSubmit={e => { e.preventDefault(); if (canSend && input.trim())
        void action.run(send, ''); }}><Input.TextArea aria-label={t("试聊消息")} placeholder={!operator ? t("当前角色无试聊权限") : !available ? t("请先保存并发布 Agent") : t("输入你的问题\u2026")} value={input} onChange={e => setInput(e.target.value)} maxLength={8000} disabled={!available || action.busy} autoSize={{ minRows: 2, maxRows: 5 }} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
        e.preventDefault();
        if (canSend && input.trim())
            void action.run(send, '');
    } }}/><div><span>{t("Enter 发送 ")}<span className="agent-composer-divider">·</span>{t(" Shift + Enter 换行")}</span><Button type="primary" htmlType="submit" aria-label={t("发送试聊消息")} shape="circle" icon={<SendOutlined aria-hidden/>} disabled={!canSend || !input.trim()} loading={action.busy}/></div></form><p className="agent-chat-disclaimer">{t("试聊使用实际模型与工具，回答内容请核实。")}</p>
    <Modal open={!inlineTrace && !!traceRun} width={920} title={t("运行详情")} onCancel={() => setTraceRun('')} footer={<Button onClick={() => setTraceRun('')}>{t("关闭")}</Button>}><Trace runId={traceRun}/></Modal>
  </div>{inlineTrace && <aside className="employee-test-trace">
    <h2>{t("运行详情")}</h2>
    {traceRun || active?.id || pendingRun || currentRun?.id
      ? <Trace runId={traceRun || active?.id || pendingRun || currentRun?.id || ''}/>
      : <Empty description={t("暂无记录")}/>}
  </aside>}</div>;
}
/**
 * Runs of a single conversation, loaded when its row is expanded. It reads the
 * runs-only endpoint on purpose: the detail endpoint also carries messages and
 * pending actions, which an expanded row has no use for and which made
 * multi-row expansion fetch the whole session body several times over.
 */
function ConversationRuns({ conversationId, onTrace }: {
    conversationId: string;
    onTrace: (runId: string) => void;
}) {
    const detail = useResource<{ items: Run[] }>(`/conversations/${conversationId}/runs`);
    if (detail.loading) return <Spin/>;
    if (detail.error) return <Alert error={detail.error}/>;
    const runs = detail.data?.items || [];
    if (!runs.length) return <p className="agent-muted">{t("该会话没有运行记录")}</p>;
    return <Table<Run> rowKey="id" size="small" pagination={false} dataSource={runs} scroll={{ x: 640 }} columns={[
        { title: 'Run ID', dataIndex: 'id', render: (id: string) => <Button className="agent-record-link" type="link" onClick={() => onTrace(id)} title={id}>{id}</Button> },
        { title: t("状态"), dataIndex: 'status', width: 110, render: (value: string) => <Badge value={value}/> },
        { title: t("错误码"), dataIndex: 'error_code', width: 220, render: (value: string | null) => value ? errorText(value) : '—' },
        { title: t("耗时"), dataIndex: 'duration', width: 110, render: (value: number | null) => value == null ? '—' : value.toFixed(2) + ' s' },
        { title: t("创建时间"), dataIndex: 'created_at', width: 190, render: (value: string) => time(value) },
    ]}/>;
}
/**
 * Engine that served the latest run. It is read from the run snapshot rather
 * than from the agent because republishing an agent can move it to another
 * engine while old runs stay on the one that actually executed them. Rows with
 * no run (and no pinned session config) show a dash instead of a guess.
 */
function EngineTag({ row }: {
    row: Conversation;
}) {
    if (!row.last_engine_id)
        return <span className="agent-muted">—</span>;
    const label = row.last_engine_id === 'react' && row.last_engine_protocol === 'native' ? t('平台对话')
        : row.last_engine_id === 'codex' && row.last_engine_protocol === 'cli_exec' ? t('Codex CLI')
            : row.last_engine_id === 'codex' && row.last_engine_protocol === 'app_server' ? 'Codex App Server'
                : row.last_engine_id;
    return <Space size={4} wrap><Tag color={row.last_engine_id === 'codex' ? 'geekblue' : 'cyan'}>{label}</Tag>{row.session_mode === 'persistent' ? <Tag>{t('employeeDetail.codexPersistent')}</Tag> : null}</Space>;
}
export function AgentRecords({ agentId }: {
    agentId: string;
}) {
    const [source, setSource] = useState('all');
    const [status, setStatus] = useState('all');
    const [query, setQuery] = useState('');
    const [search, setSearch] = useState('');
    const [page, setPage] = useState(1);
    const [pageSize, setPageSize] = useState(20);
    const [selected, setSelected] = useState<Conversation | null>(null);
    const [traceRun, setTraceRun] = useState('');
    const rows = useResource<PageResult<Conversation>>(`/agents/${agentId}/conversations?source=${source}&status=${status}&q=${encodeURIComponent(search)}&page=${page}&page_size=${pageSize}`);
    const detail = useResource<ConversationDetail>(selected ? `/conversations/${selected.id}` : null, selected ? 3000 : 0);
    useEffect(() => { const timer = setTimeout(() => { setSearch(query); setPage(1); }, 300); return () => clearTimeout(timer); }, [query]);
    return <><div className="agent-records">{selected && <div className="agent-records-heading"><Button onClick={() => setSelected(null)}>{t("返回会话列表")}</Button></div>}<Alert error={rows.error || detail.error}/>
  {!selected ? <><div className="agent-toolbar"><Select aria-label={t("会话来源")} value={source} onChange={v => { setSource(v); setPage(1); }} options={[{ value: 'all', label: t("全部来源") }, { value: 'playground', label: t("试聊") }, { value: 'business', label: t("业务会话") }]}/><Select aria-label={t("运行状态")} value={status} onChange={v => { setStatus(v); setPage(1); }} options={[{ value: 'all', label: t("全部状态") }, { value: 'failed', label: t("仅看失败") }]}/><SearchField aria-label={t("搜索会话")} placeholder={t("搜索会话标识或消息内容")} value={query} maxLength={128} onChange={e => setQuery(e.target.value)}/><Button onClick={rows.refresh}>{t("刷新")}</Button></div><Table<Conversation> rowKey="id" loading={rows.loading} dataSource={rows.data?.items || []} pagination={false} scroll={{ x: 1120 }} locale={{ emptyText: t("暂无对话记录") }} expandable={{ expandedRowRender: (row: Conversation) => <ConversationRuns conversationId={row.id} onTrace={setTraceRun}/> }} columns={[{ title: t("会话"), dataIndex: 'external_id', width: 210, render: (value: string, row: Conversation) => <Button className="agent-record-link" type="link" onClick={() => setSelected(row)} title={value}>{value}</Button> }, { title: t("最近消息"), dataIndex: 'last_message', ellipsis: true, render: (value: string) => value || t("暂无消息") }, { title: t("来源"), dataIndex: 'source', width: 90, render: (value: string) => <Tag color={value === 'playground' ? 'purple' : 'blue'}>{value === 'playground' ? t("试聊") : t("业务")}</Tag> }, { title: t("入口"), dataIndex: 'channel', width: 110, render: (value: string) => <Tag color={value === 'workspace' ? 'geekblue' : value === 'application' ? 'blue' : value === 'console' ? 'purple' : 'default'}>{{ workspace: t("AI 工作台"), application: t("服务应用"), console: t("控制台"), api: t("API 接入") }[value] || t("API 接入")}</Tag> }, { title: t("运行引擎"), key: 'engine', width: 150, render: (_: unknown, row: Conversation) => <EngineTag row={row}/> }, { title: t("状态"), dataIndex: 'mode', width: 110, render: (value: string) => <Badge value={value}/> }, { title: t("运行"), key: 'runs', width: 150, render: (_: unknown, row: Conversation) => row.run_count ? <Space size={4} wrap><span>{t("{{v0}} 次运行", { v0: row.run_count })}</span>{row.failed_count ? <Tag color="red">{t("{{v0}} 次失败", { v0: row.failed_count })}</Tag> : null}</Space> : <span className="agent-muted">{t("无运行")}</span> }, { title: t("末次运行"), dataIndex: 'last_run_status', width: 120, render: (value: string | null) => value ? <Badge value={value}/> : '—' }, { title: t("最近消息时间"), dataIndex: 'updated_at', width: 190, render: (value: string) => time(value) }]}/><Pagination className="agent-pagination" current={page} pageSize={pageSize} total={rows.data?.total || 0} showSizeChanger pageSizeOptions={[20, 50, 100]} showTotal={total => t("总共 {{v0}} 条", { v0: total })} onChange={(p, size) => { setPage(size === pageSize ? p : 1); setPageSize(size); }}/></> : <div className="agent-record-detail"><div className="agent-record-meta"><strong>{selected.external_id}</strong><Tag>{selected.source === 'playground' ? t("试聊") : t("业务会话")}</Tag><Badge value={detail.data?.mode || selected.mode}/></div>{detail.data ? <Messages key={selected.id} detail={detail.data} onTrace={setTraceRun}/> : <Spin />}{detail.error && <Button onClick={detail.refresh}>{t("重试加载")}</Button>}</div>}
  </div><Modal open={!!traceRun} width={920} title={t("运行详情")} onCancel={() => setTraceRun('')} footer={<Button onClick={() => setTraceRun('')}>{t("关闭")}</Button>}><Trace runId={traceRun}/></Modal></>;
}
