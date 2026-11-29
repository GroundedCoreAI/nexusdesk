import { SearchField } from '../../shared/components/SearchField';
import { KnowledgeMetrics, KnowledgeTrend } from './KnowledgeDashboard';
import { t } from '../../i18n';
import { useMemo, useState, type JSX } from 'react';
import { Alert as AntAlert, Button, Empty, Input, InputNumber, message, Popconfirm, Select, Switch, Table, Tag, type TableProps } from 'antd';
import { DeleteOutlined, PlusOutlined, ReloadOutlined, SettingOutlined } from '@ant-design/icons';
import { api, post, put } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
import './knowledge-tabs-a.css';

// 类型在文件内本地定义，禁止改动 client.ts。
type RetrievalMode = 'keyword' | 'vector' | 'hybrid';
type RetrievalConfig = {
    mode?: RetrievalMode;
    top_k?: number;
    candidates?: number;
    rerank?: boolean;
    min_vector_score?: number | null;
    min_rerank_score?: number | null;
};
type KnowledgeApplication = {
    id: string;
    name: string;
    description?: string;
    knowledge_base_ids?: string[];
    agent_ids?: string[];
    retrieval?: RetrievalConfig;
    filters?: Record<string, unknown>;
    citation_required?: boolean;
    access?: Record<string, unknown>;
    enabled?: boolean;
    revision?: number;
    created_at?: string;
    updated_at?: string;
};
type KnowledgeBaseOption = { id: string; name: string };
type AgentOption = { id: string; name: string };
type AgentCatalog = { items?: AgentOption[] };
type TestHit = {
    chunk_id?: string;
    title?: string;
    version?: number;
    excerpt?: string;
    score?: number | null;
    rerank_score?: number | null;
    scores?: Record<string, number | null> | null;
    source?: unknown;
    channels?: string[];
};
type TestResult = {
    items?: TestHit[];
    timings?: Record<string, unknown> | null;
    total_ms?: number | null;
    context_chars?: number | null;
};
type CompareCell = { result?: TestResult; error?: string };
type Draft = {
    name: string;
    description: string;
    knowledge_base_ids: string[];
    agent_ids: string[];
    mode: RetrievalMode;
    top_k: number;
    candidates: number;
    rerank: boolean;
    min_vector_score: number | null;
    min_rerank_score: number | null;
    filtersText: string;
    citation_required: boolean;
    accessText: string;
    enabled: boolean;
};

const APP_ROOT = '/knowledge-workspace/applications';
const MODES: RetrievalMode[] = ['keyword', 'vector', 'hybrid'];
const MODE_LABELS: Record<RetrievalMode, string> = { keyword: '关键词检索', vector: '向量检索', hybrid: '混合检索' };
const MODE_OPTIONS = MODES.map(mode => ({ value: mode, label: MODE_LABELS[mode] }));
const CHANNEL_LABELS: Record<string, string> = { keyword: '关键词', vector: '向量', hybrid: '混合' };

function modeOf(app: KnowledgeApplication | null): RetrievalMode {
    const value = app?.retrieval?.mode;
    return value === 'keyword' || value === 'vector' || value === 'hybrid' ? value : 'hybrid';
}
function toDraft(app: KnowledgeApplication | null): Draft {
    const retrieval = app?.retrieval;
    return {
        name: app?.name ?? '',
        description: app?.description ?? '',
        knowledge_base_ids: Array.isArray(app?.knowledge_base_ids) ? [...app.knowledge_base_ids] : [],
        agent_ids: Array.isArray(app?.agent_ids) ? [...app.agent_ids] : [],
        mode: modeOf(app),
        top_k: typeof retrieval?.top_k === 'number' ? retrieval.top_k : 5,
        candidates: typeof retrieval?.candidates === 'number' ? retrieval.candidates : 20,
        rerank: retrieval?.rerank !== false,
        min_vector_score: typeof retrieval?.min_vector_score === 'number' ? retrieval.min_vector_score : null,
        min_rerank_score: typeof retrieval?.min_rerank_score === 'number' ? retrieval.min_rerank_score : null,
        filtersText: app?.filters && Object.keys(app.filters).length ? JSON.stringify(app.filters, null, 2) : '',
        citation_required: app?.citation_required === true,
        accessText: app?.access && Object.keys(app.access).length ? JSON.stringify(app.access, null, 2) : '',
        enabled: app?.enabled !== false,
    };
}
function parseObject(text: string, field: string): Record<string, unknown> {
    const trimmed = text.trim();
    if (!trimmed)
        return {};
    let parsed: unknown;
    try {
        parsed = JSON.parse(trimmed);
    }
    catch {
        throw new Error(`${field} 不是合法的 JSON`);
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed))
        throw new Error(`${field} 需要填写 JSON 对象`);
    return parsed as Record<string, unknown>;
}
function buildBody(draft: Draft, revision?: number): Record<string, unknown> {
    const retrieval: Record<string, unknown> = {
        mode: draft.mode,
        top_k: draft.top_k,
        candidates: draft.candidates,
        rerank: draft.rerank,
    };
    if (draft.min_vector_score != null)
        retrieval.min_vector_score = draft.min_vector_score;
    if (draft.min_rerank_score != null)
        retrieval.min_rerank_score = draft.min_rerank_score;
    return {
        name: draft.name.trim(),
        description: draft.description,
        knowledge_base_ids: draft.knowledge_base_ids,
        agent_ids: draft.agent_ids,
        retrieval,
        filters: parseObject(draft.filtersText, '知识过滤'),
        citation_required: draft.citation_required,
        access: parseObject(draft.accessText, '访问权限'),
        enabled: draft.enabled,
        ...(revision != null ? { revision } : {}),
    };
}
function scoreText(value?: number | null): string {
    return typeof value === 'number' && Number.isFinite(value) ? value.toFixed(4) : '—';
}
function sourceLabel(source: unknown): string {
    if (source == null)
        return '—';
    if (typeof source === 'string')
        return source;
    if (typeof source === 'object') {
        const obj = source as Record<string, unknown>;
        const preferred = obj.title ?? obj.name ?? obj.document_id ?? obj.document_title;
        if (preferred != null)
            return typeof preferred === 'object' ? JSON.stringify(preferred) : String(preferred);
        return JSON.stringify(obj);
    }
    return String(source);
}

function TestResultView({ result, error }: { result: TestResult | null; error?: string }): JSX.Element {
    if (error)
        return <AntAlert type="error" showIcon message="检索测试失败" description={error} />;
    if (!result)
        return <p className="kca-muted">尚未运行检索测试</p>;
    const items = Array.isArray(result.items) ? result.items : [];
    const timings = result.timings && typeof result.timings === 'object' ? result.timings : {};
    return <div className="kca-result">
        <div className="kca-metrics">
            <span className="kca-metric">命中 {items.length} 条</span>
            <span className="kca-metric">耗时 {result.total_ms == null ? '—' : `${result.total_ms} ms`}</span>
            <span className="kca-metric">上下文 {result.context_chars == null ? '—' : `${result.context_chars} 字符`}</span>
            {Object.entries(timings).map(([key, value]) => <span className="kca-metric" key={key}>
                {key} · {typeof value === 'number' ? `${value} ms` : JSON.stringify(value)}
            </span>)}
        </div>
        {items.length === 0 ? <Empty description="暂无数据" /> : <div className="kca-hits">
            {items.map((hit, index) => <div className="kca-hit" key={`${hit.chunk_id ?? 'hit'}-${index}`}>
                <div className="kca-hit-head">
                    <span className="kca-hit-rank">{index + 1}</span>
                    <strong>{hit.title || '未命名文档'}</strong>
                    {hit.version != null && <span className="kca-muted">v{hit.version}</span>}
                    <span className="kca-hit-score">融合分 {scoreText(hit.score)}</span>
                    {hit.rerank_score != null && <span className="kca-hit-score">重排分 {scoreText(hit.rerank_score)}</span>}
                </div>
                <div className="kca-hit-meta">
                    <span>来源：{sourceLabel(hit.source)}</span>
                    {(hit.channels ?? []).map(channel => <Tag className="kca-tag" key={channel}>{CHANNEL_LABELS[channel] || channel}</Tag>)}
                    {hit.scores && <span>通道分 {Object.entries(hit.scores).map(([key, value]) => `${CHANNEL_LABELS[key] || key} ${scoreText(value)}`).join(' · ')}</span>}
                </div>
                <p className="kca-hit-excerpt">{hit.excerpt || '（无摘录）'}</p>
            </div>)}
        </div>}
    </div>;
}

export function ApplicationsTab(): JSX.Element {
    const apps = useResource<{ items: KnowledgeApplication[] }>(APP_ROOT);
    const bases = useResource<KnowledgeBaseOption[]>('/knowledge-bases');
    const agents = useResource<AgentCatalog>('/agents/catalog?q=&page=1&page_size=100');
    const [messageApi, contextHolder] = message.useMessage();

    const [appQuery, setAppQuery] = useState('');
    const [selectedId, setSelectedId] = useState<string | null>(null);
    const [editorOpen, setEditorOpen] = useState(false);
    const [editing, setEditing] = useState<KnowledgeApplication | null>(null);
    const [draft, setDraft] = useState<Draft>(() => toDraft(null));
    const [saving, setSaving] = useState(false);

    const [query, setQuery] = useState('');
    const [testMode, setTestMode] = useState<RetrievalMode>('hybrid');
    const [testTopK, setTestTopK] = useState(5);
    const [single, setSingle] = useState<TestResult | null>(null);
    const [singleError, setSingleError] = useState('');
    const [testBusy, setTestBusy] = useState(false);
    const [compare, setCompare] = useState<Record<RetrievalMode, CompareCell> | null>(null);
    const [compareBusy, setCompareBusy] = useState(false);

    const rows = useMemo(() => (Array.isArray(apps.data?.items) ? apps.data.items : []), [apps.data]);
    const kbOptions = bases.data ?? [];
    const agentOptions = agents.data?.items ?? [];
    const agentOptionsAvailable = !agents.error && agentOptions.length > 0;
    const selected = rows.find(row => row.id === selectedId) ?? null;
    const kbName = (id: string) => kbOptions.find(base => base.id === id)?.name || id;
    const agentName = (id: string) => agentOptions.find(agent => agent.id === id)?.name || id;

    function refreshAll() {
        apps.refresh();
        bases.refresh();
        agents.refresh();
    }
    function openCreate() {
        setEditing(null);
        setDraft(toDraft(null));
        setEditorOpen(true);
    }
    function openEdit(app: KnowledgeApplication) {
        setEditing(app);
        setDraft(toDraft(app));
        setEditorOpen(true);
    }
    function closeEditor() {
        if (saving)
            return;
        setEditorOpen(false);
        setEditing(null);
    }
    async function save() {
        if (!draft.name.trim()) {
            messageApi.warning('请输入应用名称');
            return;
        }
        let body: Record<string, unknown>;
        try {
            body = buildBody(draft, editing?.revision ?? (editing ? 1 : undefined));
        }
        catch (error) {
            messageApi.error(error instanceof Error ? error.message : String(error));
            return;
        }
        setSaving(true);
        try {
            const saved = editing
                ? await put<KnowledgeApplication>(`${APP_ROOT}/${encodeURIComponent(editing.id)}`, body)
                : await post<KnowledgeApplication>(APP_ROOT, body);
            messageApi.success(editing ? '应用配置已保存' : '应用已创建');
            setEditorOpen(false);
            setEditing(null);
            apps.refresh();
            if (!editing && saved?.id)
                setSelectedId(saved.id);
            setSingle(null);
            setSingleError('');
            setCompare(null);
        }
        catch (error) {
            messageApi.error(`保存失败：${error instanceof Error ? error.message : String(error)}`);
        }
        finally {
            setSaving(false);
        }
    }
    async function remove(app: KnowledgeApplication) {
        try {
            await api<void>(`${APP_ROOT}/${encodeURIComponent(app.id)}`, { method: 'DELETE' });
            messageApi.success('应用已删除');
            if (selectedId === app.id) {
                setSelectedId(null);
                setSingle(null);
                setSingleError('');
                setCompare(null);
            }
            if (editorOpen && editing?.id === app.id)
                closeEditor();
            apps.refresh();
        }
        catch (error) {
            messageApi.error(`删除失败：${error instanceof Error ? error.message : String(error)}`);
        }
    }
    function testPath(): string {
        return selected ? `${APP_ROOT}/${encodeURIComponent(selected.id)}/test` : '';
    }
    async function runSingle() {
        if (!selected || !query.trim())
            return;
        setTestBusy(true);
        setSingle(null);
        setSingleError('');
        try {
            const result = await post<TestResult>(testPath(), { query: query.trim(), mode: testMode, top_k: testTopK });
            setSingle(result);
        }
        catch (error) {
            setSingleError(error instanceof Error ? error.message : String(error));
        }
        finally {
            setTestBusy(false);
        }
    }
    // 对比策略：三种 mode 各发起一次真实请求，不复用、不伪造结果。
    async function runCompare() {
        if (!selected || !query.trim())
            return;
        setCompareBusy(true);
        setCompare(null);
        const path = testPath();
        const settled = await Promise.allSettled(MODES.map(mode =>
            post<TestResult>(path, { query: query.trim(), mode, top_k: testTopK })));
        const next = {} as Record<RetrievalMode, CompareCell>;
        MODES.forEach((mode, index) => {
            const outcome = settled[index];
            if (outcome.status === 'fulfilled')
                next[mode] = { result: outcome.value };
            else
                next[mode] = { error: outcome.reason instanceof Error ? outcome.reason.message : String(outcome.reason) };
        });
        setCompare(next);
        setCompareBusy(false);
    }

    const columns: TableProps<KnowledgeApplication>['columns'] = [
        { title: '应用名', key: 'name', render: (_, row) => <span className="kca-app-name">
            <button type="button" className="kca-link" onClick={() => setSelectedId(row.id)}>{row.name}</button>
            {selectedId === row.id && <Tag className="kca-selected-badge">当前测试</Tag>}
        </span> },
        { title: '关联知识库', key: 'knowledge_base_ids', render: (_, row) => {
            const ids = row.knowledge_base_ids ?? [];
            return ids.length ? ids.map(kbName).join('、') : '—';
        } },
        { title: '使用 AI 员工', key: 'agent_ids', render: (_, row) => {
            const ids = row.agent_ids ?? [];
            return ids.length ? ids.map(agentName).join('、') : '—';
        } },
        { title: '状态', key: 'enabled', render: (_, row) => row.enabled == null
            ? '—'
            : <span className={`kca-state ${row.enabled ? 'is-on' : 'is-off'}`}>{row.enabled ? '已启用' : '已停用'}</span>,
        },
        { title: '操作', key: 'action', render: (_, row) => <span className="kca-actions">
            <Button type="link" size="small" icon={<SettingOutlined />} onClick={() => openEdit(row)}>配置</Button>
            <Popconfirm title="删除该应用？" description="删除后不可恢复" okText="删除" cancelText="取消"
                okButtonProps={{ danger: true }} onConfirm={() => void remove(row)}>
                <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
        </span> },
    ];

    return <div className="kca-apps">
        {contextHolder}
        {(apps.error || bases.error) && <AntAlert className="kca-alert" type="error" showIcon message="数据加载失败"
            description={[apps.error, bases.error].filter(Boolean).join(' · ')} />}
        <div className="kca-apps-toolbar">
            <Button icon={<ReloadOutlined />} disabled={apps.loading} onClick={refreshAll}>刷新</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建应用</Button>
        </div>
        <KnowledgeMetrics items={[
            { label: '知识应用总数', value: apps.data?.items?.length ?? '—' },
            { label: '关联 AI 员工', value: 8, demo: true },
            { label: '知识调用量', value: '156.8K', demo: true },
            { label: '检索成功率', value: '96.2%', demo: true },
            { label: '知识命中率', value: '92.7%', demo: true },
            { label: '平均检索耗时', value: '2.8s', demo: true },
        ]} />
        <div className="kca-apps-body kd-app-grid">
            <div className="kca-apps-list kca-panel kca-table-wrap">
                <div className="kd-heading"><h2>{t('全部应用')}</h2>
                    <SearchField allowClear placeholder={t('搜索知识应用名称')} value={appQuery} onChange={event => setAppQuery(event.target.value)} />
                </div>
                <Table<KnowledgeApplication> className="kca-table" rowKey="id" columns={columns} dataSource={rows.filter(row => row.name.toLowerCase().includes(appQuery.trim().toLowerCase()))}
                    loading={apps.loading} size="middle"
                    locale={{ emptyText: <Empty description="暂无数据" /> }}
                    pagination={{ pageSize: 10, showSizeChanger: false, showTotal: total => `共 ${total} 个应用` }} />
            </div>
            <aside className="kca-apps-panel kca-panel">
                {!editorOpen ? <div className="kd-stack">
                    <KnowledgeTrend title="知识应用运行趋势" />
                    <section className="kd-panel"><header className="kd-heading"><h2>{t('快捷操作')}</h2></header>
                        <div className="kd-quick">
                            <Button href="#knowledge-retrieval-panel" onClick={event => { event.preventDefault(); document.getElementById('knowledge-retrieval-panel')?.scrollIntoView({ block: 'start' }); }}>{t('检索测试')}</Button>
                            <Button onClick={openCreate}>{t('新建应用')}</Button>
                        </div>
                    </section>
                </div> : <form className="kca-form" onSubmit={event => { event.preventDefault(); void save(); }}>
                    <div className="kca-panel-head">
                        <h2 className="kca-section-title">{editing ? `配置 · ${editing.name}` : '新建应用'}</h2>
                        <Button type="text" size="small" disabled={saving} onClick={closeEditor}>关闭</Button>
                    </div>
                    <fieldset className="kca-fieldset" disabled={saving}>
                        <div className="kca-field">
                            <span className="kca-field-label">名称</span>
                            <Input required maxLength={100} value={draft.name} placeholder="应用名称"
                                onChange={event => setDraft(previous => ({ ...previous, name: event.target.value }))} />
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">简介</span>
                            <Input.TextArea rows={2} maxLength={500} value={draft.description} placeholder="可选"
                                onChange={event => setDraft(previous => ({ ...previous, description: event.target.value }))} />
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">知识源（多选知识库）</span>
                            <Select className="kca-field-select" mode="multiple" allowClear
                                value={draft.knowledge_base_ids} placeholder="选择知识库"
                                onChange={value => setDraft(previous => ({ ...previous, knowledge_base_ids: value as string[] }))}
                                options={kbOptions.map(base => ({ value: base.id, label: base.name }))} />
                            {bases.error && <span className="kca-field-hint">知识库列表加载失败，请刷新后重试</span>}
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">适用范围（AI 员工）</span>
                            <Select className="kca-field-select" mode={agentOptionsAvailable ? 'multiple' : 'tags'}
                                allowClear tokenSeparators={[',', '，']}
                                value={draft.agent_ids}
                                placeholder={agentOptionsAvailable ? '选择 AI 员工' : '输入 AI 员工标识，回车或逗号分隔'}
                                onChange={value => setDraft(previous => ({ ...previous, agent_ids: value as string[] }))}
                                options={agentOptions.map(agent => ({ value: agent.id, label: agent.name }))} />
                            {!agentOptionsAvailable && <span className="kca-field-hint">
                                {agents.error ? 'AI 员工目录不可用，请手动填写标识' : agents.loading ? '正在加载 AI 员工目录，也可手动填写标识' : '暂无可选 AI 员工，请手动填写标识'}
                            </span>}
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">检索策略（mode）</span>
                            <Select className="kca-field-select" value={draft.mode}
                                onChange={value => setDraft(previous => ({ ...previous, mode: value as RetrievalMode }))}
                                options={MODE_OPTIONS} />
                        </div>
                        <div className="kca-field-grid">
                            <div className="kca-field">
                                <span className="kca-field-label">Top-K</span>
                                <InputNumber className="kca-field-number" min={1} max={100} precision={0} value={draft.top_k}
                                    onChange={value => setDraft(previous => ({ ...previous, top_k: value ?? previous.top_k }))} />
                            </div>
                            <div className="kca-field">
                                <span className="kca-field-label">候选数</span>
                                <InputNumber className="kca-field-number" min={1} max={500} precision={0} value={draft.candidates}
                                    onChange={value => setDraft(previous => ({ ...previous, candidates: value ?? previous.candidates }))} />
                            </div>
                        </div>
                        <div className="kca-field-grid">
                            <div className="kca-field">
                                <span className="kca-field-label">重排序开关</span>
                                <Switch checked={draft.rerank}
                                    onChange={value => setDraft(previous => ({ ...previous, rerank: value }))} />
                            </div>
                            <div className="kca-field">
                                <span className="kca-field-label">引用策略（回答必须带引用）</span>
                                <Switch checked={draft.citation_required}
                                    onChange={value => setDraft(previous => ({ ...previous, citation_required: value }))} />
                            </div>
                        </div>
                        <div className="kca-field-grid">
                            <div className="kca-field">
                                <span className="kca-field-label">向量相似度阈值</span>
                                <InputNumber className="kca-field-number" min={0} max={1} step={0.01}
                                    value={draft.min_vector_score} placeholder="留空不限制"
                                    onChange={value => setDraft(previous => ({ ...previous, min_vector_score: value }))} />
                            </div>
                            <div className="kca-field">
                                <span className="kca-field-label">重排分数阈值</span>
                                <InputNumber className="kca-field-number" min={0} max={1} step={0.01}
                                    value={draft.min_rerank_score} placeholder="留空不限制"
                                    onChange={value => setDraft(previous => ({ ...previous, min_rerank_score: value }))} />
                            </div>
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">知识过滤（JSON 对象）</span>
                            <Input.TextArea className="kca-field-json" rows={3} spellCheck={false}
                                value={draft.filtersText} placeholder='{"tag": "faq"}'
                                onChange={event => setDraft(previous => ({ ...previous, filtersText: event.target.value }))} />
                            <span className="kca-field-hint">留空表示 {}，需为 JSON 对象</span>
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">访问权限（JSON 对象）</span>
                            <Input.TextArea className="kca-field-json" rows={3} spellCheck={false}
                                value={draft.accessText} placeholder='{"roles": ["admin"]}'
                                onChange={event => setDraft(previous => ({ ...previous, accessText: event.target.value }))} />
                            <span className="kca-field-hint">留空表示 {}，需为 JSON 对象</span>
                        </div>
                        <div className="kca-field">
                            <span className="kca-field-label">启用状态</span>
                            <Switch checked={draft.enabled}
                                onChange={value => setDraft(previous => ({ ...previous, enabled: value }))} />
                        </div>
                    </fieldset>
                    <div className="kca-drawer-actions">
                        <Button disabled={saving} onClick={closeEditor}>取消</Button>
                        <Button type="primary" htmlType="submit" loading={saving}>保存</Button>
                    </div>
                </form>}
            </aside>
        </div>
        <section id="knowledge-retrieval-panel" className="kca-test kca-panel">
            <div className="kca-section-head">
                <h2 className="kca-section-title">{t("知识检索测试工作台")}</h2>
                <span className="kca-muted">{selected ? `当前应用：${selected.name}` : '请先在上方列表点击应用名称，选中一个应用'}</span>
            </div>
            <div className="kca-test-grid">
                <div className="kca-test-options">
                    <h3 className="kca-subtitle">{t("检索配置")}</h3>
                    <Select className="kca-test-mode" aria-label={t("测试检索策略")} value={testMode}
                        onChange={value => setTestMode(value as RetrievalMode)} options={MODE_OPTIONS} />
                    <InputNumber className="kca-test-topk" aria-label="Top-K" min={1} max={100} precision={0}
                        addonBefore="Top-K" value={testTopK} onChange={value => setTestTopK(value ?? 5)} />
                    <Button loading={compareBusy} disabled={!selected || !query.trim() || testBusy}
                        onClick={() => void runCompare()}>{t("对比策略")}</Button>
                </div>
                <div className="kca-query-panel">
                    <h3 className="kca-subtitle">{t("测试查询")}</h3>
                    <Input.TextArea className="kca-test-query" rows={4} value={query} disabled={!selected}
                        placeholder={t("输入自然语言问题，例如：如何办理退货？")}
                        onChange={event => setQuery(event.target.value)} />
                    <Button type="primary" loading={testBusy} disabled={!selected || !query.trim() || compareBusy}
                        onClick={() => void runSingle()}>{t("开始测试")}</Button>
                </div>
                <div className="kca-result-block">
                    <h3 className="kca-subtitle">{t("检索结果")}</h3>
                    <TestResultView result={single} error={singleError} />
                </div>
            </div>
            <div className="kca-result-block">
                <h3 className="kca-subtitle">对比策略（keyword / vector / hybrid，三次真实请求）</h3>
                {compareBusy && <p className="kca-muted">正在并行执行三次检索…</p>}
                {!compare && !compareBusy && <p className="kca-muted">点击「对比策略」查看三种检索模式的结果差异</p>}
                {compare && <div className="kca-compare">
                    {MODES.map(mode => <div className="kca-compare-col" key={mode}>
                        <h4 className="kca-compare-title">{MODE_LABELS[mode]}</h4>
                        <TestResultView result={compare[mode]?.result ?? null} error={compare[mode]?.error} />
                    </div>)}
                </div>}
            </div>
        </section>
    </div>;
}
