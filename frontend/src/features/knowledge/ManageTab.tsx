import { useMemo, useState, type JSX } from 'react';
import { Alert as AntAlert, Button, Empty, Input, message, Modal, Select, Table, Tag, type TableProps } from 'antd';
import { PlusOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { post } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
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
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN');
}

export function ManageTab({ onEnter }: { onEnter: (kbId: string, kbName: string) => void }): JSX.Element {
    const list = useResource<KnowledgeBase[]>('/knowledge-bases');
    const [messageApi, contextHolder] = message.useMessage();
    const [query, setQuery] = useState('');
    const [category, setCategory] = useState(ALL_CATEGORY);
    const [createOpen, setCreateOpen] = useState(false);
    const [newName, setNewName] = useState('');
    const [saving, setSaving] = useState(false);

    const rows = list.data ?? [];
    const categories = useMemo(
        () => Array.from(new Set(rows.map(categoryOf))).sort((a, b) => a.localeCompare(b, 'zh-CN')),
        [rows],
    );
    const visible = useMemo(() => rows.filter(row =>
        (category === ALL_CATEGORY || categoryOf(row) === category)
        && (!query.trim() || row.name.toLowerCase().includes(query.trim().toLowerCase())),
    ), [rows, category, query]);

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
        { title: '知识库名称', key: 'name', render: (_, row) => <strong className="kca-kb-name">{row.name}</strong> },
        { title: '分类', key: 'category', render: (_, row) => categoryOf(row) },
        { title: '标签', key: 'tags', render: (_, row) => {
            const tags = tagsOf(row);
            return tags.length
                ? <span className="kca-tags">{tags.map(tag => <Tag className="kca-tag" key={tag}>{tag}</Tag>)}</span>
                : <span className="kca-muted">—</span>;
        } },
        { title: '文档数', key: 'document_count', render: (_, row) => (row.document_count == null ? '—' : row.document_count) },
        { title: '状态', key: 'status', render: (_, row) => {
            const state = statusOf(row);
            return <span className={`kca-state ${state.on ? 'is-on' : 'is-off'}`}>{state.label}</span>;
        } },
        { title: '更新人', key: 'updated_by', render: (_, row) => row.updated_by || '—' },
        { title: '更新时间', key: 'updated_at', render: (_, row) => timeText(row.updated_at) },
        { title: '操作', key: 'action', render: (_, row) =>
            <Button type="link" size="small" onClick={() => onEnter(row.id, row.name)}>进入工作台</Button>,
        },
    ];

    return <div className="kca-manage">
        {contextHolder}
        {list.error && <AntAlert className="kca-alert" type="error" showIcon message="知识库列表加载失败" description={list.error} />}
        <div className="kca-toolbar">
            <Input className="kca-search" allowClear prefix={<SearchOutlined />} aria-label="搜索知识库名称" placeholder="搜索知识库名称" value={query} onChange={event => setQuery(event.target.value)} />
            <Select className="kca-category" aria-label="按分类筛选" value={category} onChange={setCategory}
                options={[{ value: ALL_CATEGORY, label: '全部分类' }, ...categories.map(value => ({ value, label: value }))]} />
            <Button icon={<ReloadOutlined />} aria-label="刷新知识库列表" disabled={list.loading} onClick={list.refresh}>刷新</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => { setNewName(''); setCreateOpen(true); }}>新建知识库</Button>
        </div>
        <div className="kca-panel kca-table-wrap">
            <Table<KnowledgeBase> className="kca-table" rowKey="id" columns={columns} dataSource={visible}
                loading={list.loading} size="middle"
                locale={{ emptyText: <Empty description="暂无数据" /> }}
                pagination={{ pageSize: 10, showSizeChanger: false, showTotal: total => `共 ${total} 个知识库` }} />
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
