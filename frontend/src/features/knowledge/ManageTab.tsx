import { SearchField } from '../../shared/components/SearchField';
import { useMemo, useState, type JSX } from 'react';
import { Pagination, Segmented, Alert as AntAlert, Button, Empty, Input, message, Modal, Select, Table, Tag, type TableProps } from 'antd';
import { BookOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { dateTime, locale, number, t } from '../../i18n';
import { post } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
import { KnowledgeMetrics } from './KnowledgeDashboard';
import './knowledge-tabs-a.css';

// 类型在文件内本地定义，禁止改动 client.ts。
type KnowledgeBaseSpec = {
    category?: string;
    tags?: unknown;
    status?: string;
    description?: string;
    owner?: string;
};
type KnowledgeBase = {
    id: string;
    name: string;
    enabled?: boolean;
    document_count?: number;
    created_at?: string;
    spec?: KnowledgeBaseSpec | null;
    updated_at?: string;
    updated_by?: string;
};

const ALL_CATEGORY = '__kc_all_category__';
const statusText: Record<string, string> = {
    enabled: '已启用',
    disabled: '已停用',
    active: '启用中',
    draft: '草稿',
    published: '已发布',
    archived: '已归档',
};

function categoryOf(row: KnowledgeBase): string {
    const value = row.spec?.category;
    return typeof value === 'string' && value.trim() ? value : '未分类';
}
function tagsOf(row: KnowledgeBase): string[] {
    const value = row.spec?.tags;
    return Array.isArray(value) ? value.filter((tag): tag is string => typeof tag === 'string') : [];
}
function statusOf(row: KnowledgeBase): { label: string; on: boolean } {
    const raw = row.spec?.status;
    if (typeof raw === 'string' && raw.trim())
        return { label: statusText[raw] || raw, on: raw !== 'disabled' && raw !== 'archived' };
    if (row.enabled == null)
        return { label: '—', on: false };
    return row.enabled ? { label: '已启用', on: true } : { label: '已停用', on: false };
}
function timeText(value?: string): string {
    if (!value)
        return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : dateTime(value);
}

export function ManageTab({ onEnter }: { onEnter: (kbId: string, kbName: string) => void }): JSX.Element {
    const list = useResource<KnowledgeBase[]>('/knowledge-bases');
    const [messageApi, contextHolder] = message.useMessage();
    const [layout, setLayout] = useState<'cards' | 'table'>('cards');
    const [page, setPage] = useState(1);
    const [query, setQuery] = useState('');
    const [category, setCategory] = useState(ALL_CATEGORY);
    const [tag, setTag] = useState<string>();
    const [statusFilter, setStatusFilter] = useState<boolean>();
    const [createOpen, setCreateOpen] = useState(false);
    const [newName, setNewName] = useState('');
    const [saving, setSaving] = useState(false);

    const rows = list.data ?? [];
    const categories = useMemo(() => {
        const counts = new Map<string, number>();
        rows.forEach(row => {
            const name = categoryOf(row);
            counts.set(name, (counts.get(name) ?? 0) + 1);
        });
        return [...counts].sort(([a], [b]) => a.localeCompare(b, locale()));
    }, [rows]);
    const availableTags = [...new Set(rows.flatMap(tagsOf))].sort();
    const searchText = query.trim().toLocaleLowerCase(locale());
    const visible = rows.filter(row =>
        (category === ALL_CATEGORY || categoryOf(row) === category)
        && (!tag || tagsOf(row).includes(tag))
        && (statusFilter === undefined || statusOf(row).on === statusFilter)
        && (!searchText || [row.name, row.spec?.description ?? '', ...tagsOf(row)]
            .some(value => value.toLocaleLowerCase(locale()).includes(searchText))),
    );

    async function createKb() {
        const name = newName.trim();
        if (!name) {
            messageApi.warning('请输入知识库名称');
            return;
        }
        setSaving(true);
        try {
            await post<KnowledgeBase>('/knowledge-bases', { name });
            messageApi.success('知识库已创建');
            setCreateOpen(false);
            setNewName('');
            list.refresh();
        }
        catch (error) {
            messageApi.error(`创建失败：${error instanceof Error ? error.message : String(error)}`);
        }
        finally {
            setSaving(false);
        }
    }

    const columns: TableProps<KnowledgeBase>['columns'] = [
        { title: '知识库名称', key: 'name', render: (_, row) => <div className="kca-library-name">
            <span className="kca-library-icon" aria-hidden="true"><BookOutlined /></span>
            <div><button className="kca-kb-name" onClick={() => onEnter(row.id, row.name)}>{row.name}</button>
                {row.spec?.description && <small>{row.spec.description}</small>}</div>
        </div> },
        { title: '分类', key: 'category', render: (_, row) => categoryOf(row) },
        { title: '标签', key: 'tags', render: (_, row) => {
            const tags = tagsOf(row);
            return tags.length
                ? <span className="kca-tags">{tags.map(tag => <Tag className="kca-tag" key={tag}>{tag}</Tag>)}</span>
                : <span className="kca-muted">—</span>;
        } },
        { title: '文档数', key: 'document_count', sorter: (a, b) => (a.document_count ?? 0) - (b.document_count ?? 0), render: (_, row) => (row.document_count == null ? '—' : row.document_count) },
        { title: '状态', key: 'status', render: (_, row) => {
            const state = statusOf(row);
            return <span className={`kca-state ${state.on ? 'is-on' : 'is-off'}`}>{state.label}</span>;
        } },
        { title: '更新人', key: 'updated_by', render: (_, row) => row.updated_by || '—' },
        { title: '更新时间', key: 'updated_at', sorter: (a, b) => (a.updated_at || '').localeCompare(b.updated_at || ''), render: (_, row) => timeText(row.updated_at) },
        { title: '操作', key: 'action', render: (_, row) =>
            <Button type="link" size="small" onClick={() => onEnter(row.id, row.name)}>进入工作台</Button>,
        },
    ];

    const pageSize = 6;
    const currentPage = Math.min(page, Math.max(1, Math.ceil(visible.length / pageSize)));
    const published = rows.filter(row => row.spec?.status === 'published').length;
    return <div className="kca-manage kd-stack">
        {contextHolder}
        {list.error && <AntAlert className="kca-alert" type="error" showIcon message="知识库列表加载失败" description={list.error} />}
        <KnowledgeMetrics items={[
            { label: '知识库总数', value: number(rows.length) },
            { label: '已发布', value: rows.some(row => row.spec?.status) ? number(published) : '—' },
            { label: '待发布', value: rows.some(row => row.spec?.status) ? number(rows.filter(row => row.spec?.status === 'draft').length) : '—' },
            { label: '索引异常', value: '—' },
        ]} />
        <div className={layout === 'table' ? 'kca-library-layout' : 'kd-library-cards'}>
            {layout === "table" && <aside className="kca-panel kca-facets">
                <h2>{t("知识库分类")}</h2>
                {[ [ALL_CATEGORY, rows.length] as const, ...categories ].map(([value, count]) =>
                    <button key={value} type="button" aria-pressed={category === value} onClick={() => setCategory(value)}>
                        <span>{value === ALL_CATEGORY ? t("全部") : value}</span><span>{number(count)}</span>
                    </button>)}
                {!!availableTags.length && <Select className="kca-tag-filter" allowClear showSearch
                    aria-label={t("标签筛选")} placeholder={t("标签筛选")} value={tag} onChange={setTag}
                    options={availableTags.map(value => ({ value, label: value }))} />}
            </aside>}
            <section className="kca-panel kca-table-wrap">
                <div className="kca-toolbar ui-filterbar">
                    <h2>{t("知识库列表")}</h2>
                    <SearchField className="kca-search" allowClear  aria-label={t("搜索知识库")} placeholder={t("搜索知识库名称、描述或标签")} value={query} onChange={event => { setQuery(event.target.value); setPage(1); }} />
                    <Select allowClear className="kca-status-filter" aria-label={t("全部状态")} placeholder={t("全部状态")} value={statusFilter === undefined ? undefined : String(statusFilter)}
                        onChange={value => setStatusFilter(value === undefined ? undefined : value === 'true')}
                        options={[{ value: 'true', label: t("已启用") }, { value: 'false', label: t("已停用") }]} />
                    {layout === 'cards' && <Select allowClear aria-label={t("知识库分类")} placeholder={t("全部分类")}
                        value={category === ALL_CATEGORY ? undefined : category}
                        onChange={value => { setCategory(value ?? ALL_CATEGORY); setPage(1); }}
                        options={categories.map(([value]) => ({ value, label: value }))} />}
                    <Segmented value={layout} onChange={setLayout} options={[
                        { value: 'cards', label: t("卡片") }, { value: 'table', label: t("列表") },
                    ]} />
                    <Button icon={<ReloadOutlined />} aria-label={t("刷新")} disabled={list.loading} onClick={list.refresh} />
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => { setNewName(''); setCreateOpen(true); }}>{t("新建知识库")}</Button>
                </div>
                {layout === 'cards' ? <div className="kd-stack">
                    <div className="kd-card-grid">
                        {visible.slice((currentPage - 1) * pageSize, currentPage * pageSize).map(row =>
                            <article className="kd-panel kd-library-card" key={row.id}>
                                <header className="kd-heading">
                                    <span className="kca-library-icon" aria-hidden><BookOutlined /></span>
                                    <h3><button className="kca-kb-name" onClick={() => onEnter(row.id, row.name)}>{row.name}</button></h3>
                                    <Tag color={statusOf(row).on ? 'green' : 'orange'}>{t(statusOf(row).label)}</Tag>
                                </header>
                                {row.spec?.description && <p className="kd-muted">{row.spec.description}</p>}
                                <div><Tag color="blue">{categoryOf(row)}</Tag>{tagsOf(row).map(value => <Tag key={value}>{value}</Tag>)}</div>
                                <dl className="kd-library-meta">
                                    <div><dt>{t("文档数")}</dt><dd>{row.document_count ?? '—'}</dd></div>
                                    <div><dt>{t("更新时间")}</dt><dd>{timeText(row.updated_at)}</dd></div>
                                </dl>
                                <footer><Button type="link" onClick={() => onEnter(row.id, row.name)}>{t("查看详情")} →</Button></footer>
                            </article>)}
                    </div>
                    {!visible.length && <Empty description={t(list.loading ? "加载中" : "暂无数据")} />}
                    <Pagination current={currentPage} pageSize={pageSize} total={visible.length} onChange={setPage} showSizeChanger={false} />
                </div> : <Table<KnowledgeBase> className="kca-table" rowKey="id" columns={columns} dataSource={visible}
                    loading={list.loading} size="middle" scroll={{ x: 820 }}
                    locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t("暂无数据")} /> }}
                    pagination={{ pageSize: 10, showSizeChanger: false, showTotal: total => t("共 {{count}} 个知识库", { count: total }) }} />}
            </section>
        </div>
        <Modal title="新建知识库" open={createOpen} onCancel={() => { if (!saving) setCreateOpen(false); }}
            onOk={() => void createKb()} okText="创建" cancelText="取消" confirmLoading={saving}
            okButtonProps={{ disabled: !newName.trim() }} closable={!saving} maskClosable={!saving}>
            <div className="kca-field">
                <span className="kca-field-label">知识库名称</span>
                <Input autoFocus maxLength={100} value={newName} placeholder="输入知识库名称"
                    onChange={event => setNewName(event.target.value)}
                    onPressEnter={() => { if (newName.trim()) void createKb(); }} />
            </div>
        </Modal>
    </div>;
}
