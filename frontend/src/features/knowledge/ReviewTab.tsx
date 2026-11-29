import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { t } from '../../i18n';
import { KnowledgeMetrics } from './KnowledgeDashboard';
import { useState } from 'react';
import type { JSX } from 'react';
import { Alert, Button, Empty, Input, Select, Space, Spin, Table, Tag, message } from 'antd';
import type { TableColumnsType } from 'antd';
import { post } from '../../shared/api/client';
import { useResource } from '../../shared/components/ui';
import './knowledge-tabs-b.css';

// 类型全部在本文件内本地定义，不修改 client.ts（施工契约 4.3）。
// 契约 2.3：status = pending|reviewing|approved|rejected|staged|published|withdrawn|expired。
type KnowledgeReview = {
    id: string;
    tenant_id?: string;
    kb_id?: string | null;
    document_id?: string | null;
    version?: number | null;
    // 知识名称 / 所属知识库名称：后端可能以不同字段带出，缺失时回退到真实 id。
    name?: string | null;
    title?: string | null;
    document_title?: string | null;
    kb_name?: string | null;
    knowledge_base_name?: string | null;
    source?: string | null;
    submitter?: string | null;
    status: string;
    quality_report?: Record<string, unknown>;
    reviewer?: string | null;
    comment?: string | null;
    created_at?: string;
    updated_at?: string;
};

// 契约 3.3：decision 枚举。
type ReviewDecision = 'approve' | 'reject' | 'return' | 'stage' | 'publish' | 'withdraw';

// 契约 3.3：GET /reviews/{id}/diff 响应形状。
type ReviewDiff = {
    before: string;
    after: string;
    before_version: number;
    after_version: number;
};

const STATUS_LABELS: Record<string, string> = {
    pending: '待审核',
    reviewing: '审核中',
    approved: '已通过',
    rejected: '已驳回',
    staged: '待发布',
    published: '已发布',
    withdrawn: '已撤回',
    expired: '已过期',
};
const STATUS_OPTIONS = Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label }));

const DECISIONS: { value: ReviewDecision; label: string; primary?: boolean; danger?: boolean }[] = [
    { value: 'approve', label: '通过', primary: true },
    { value: 'reject', label: '驳回', danger: true },
    { value: 'return', label: '退回' },
    { value: 'stage', label: '标记待发布' },
    { value: 'publish', label: '发布' },
    { value: 'withdraw', label: '撤回' },
];

function reviewName(row: KnowledgeReview): string {
    return row.name || row.title || row.document_title || row.document_id || row.id;
}
function kbLabel(row: KnowledgeReview): string {
    return row.kb_name || row.knowledge_base_name || row.kb_id || '—';
}
function statusLabel(status: string): string {
    return STATUS_LABELS[status] || status;
}
// 发布控制状态与审核状态分开呈现：只从真实的 status 派生，不新增状态值。
function publishControlLabel(status: string): string {
    if (status === 'staged') return '待发布（staged）';
    if (status === 'published') return '已发布（published）';
    return '未进入发布流程';
}
function formatTime(value?: string): string {
    if (!value) return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN');
}

function ReviewDetail({ review, onBack, onDecided }: {
    review: KnowledgeReview;
    onBack: () => void;
    onDecided: () => void;
}): JSX.Element {
    const diff = useResource<ReviewDiff>(`/knowledge-workspace/reviews/${encodeURIComponent(review.id)}/diff`);
    const [comment, setComment] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');

    async function decide(decision: ReviewDecision) {
        if (decision === 'reject' && !comment.trim()) {
            setError('驳回时请填写驳回原因');
            return;
        }
        setBusy(true);
        setError('');
        try {
            await post(`/knowledge-workspace/reviews/${encodeURIComponent(review.id)}/decision`, {
                decision,
                ...(comment.trim() ? { comment: comment.trim() } : {}),
            });
            message.success('审核决策已提交');
            setComment('');
            onDecided();
        }
        catch (e) {
            const raw = e instanceof Error ? e.message : '提交审核决策失败';
            setError(raw);
            message.error(raw);
        }
        finally {
            setBusy(false);
        }
    }

    return <div className="kcb-detail">
        <div className="kcb-detail-head">
            <Button onClick={onBack} disabled={busy}>返回队列</Button>
            <div>
                <h2>{reviewName(review)}</h2>
                <p>审核详情 · 版本 v{review.version ?? '—'}</p>
            </div>
        </div>

        <div className="kcb-meta-grid">
            <div className="kcb-meta"><span className="kcb-meta-label">来源</span><strong className="kcb-meta-value">{review.source || '—'}</strong></div>
            <div className="kcb-meta"><span className="kcb-meta-label">所属知识库</span><strong className="kcb-meta-value">{kbLabel(review)}</strong></div>
            <div className="kcb-meta"><span className="kcb-meta-label">提交人</span><strong className="kcb-meta-value">{review.submitter || '—'}</strong></div>
            <div className="kcb-meta"><span className="kcb-meta-label">提交时间</span><strong className="kcb-meta-value">{formatTime(review.created_at)}</strong></div>
            <div className="kcb-meta"><span className="kcb-meta-label">审核状态</span><strong className="kcb-meta-value"><StatusLabel status={review.status}>{statusLabel(review.status)}</StatusLabel></strong></div>
            <div className="kcb-meta"><span className="kcb-meta-label">发布控制状态</span><strong className="kcb-meta-value"><Tag color={review.status === 'published' ? 'green' : 'default'}>{publishControlLabel(review.status)}</Tag></strong></div>
        </div>
        <p className="kcb-hint">审核状态取自 status 枚举；发布控制状态单独呈现 staged / published，两者不合并为一个字段。</p>

        <section className="kcb-panel">
            <h3 className="kcb-panel-title">原文档内容</h3>
            {diff.error && <Alert type="error" showIcon title="版本内容加载失败" description={diff.error} action={<Button size="small" onClick={diff.refresh}>重试</Button>} />}
            <Spin spinning={diff.loading}>
                <pre className="kcb-doc">{diff.data?.after || '（当前版本暂无内容）'}</pre>
            </Spin>
            <p className="kcb-hint">内容来自版本 diff 的 after 字段（当前版本全文），未做补全或生成。</p>
        </section>

        <section className="kcb-panel">
            <h3 className="kcb-panel-title">自动质量检查</h3>
            <Alert type="info" showIcon title="阶段二开放" description="本阶段不提供自动质量检查报告（quality_report 固定为空），不展示评分、检查项或结论。" />
            <div className="kcb-quality-placeholder">
                <span>质量评分 / 检查项 / 结论</span>
                <span className="kcb-quality-tag">阶段二开放</span>
            </div>
        </section>

        <section className="kcb-panel">
            <h3 className="kcb-panel-title">版本 diff</h3>
            {diff.error && <Alert type="error" showIcon title="版本 diff 加载失败" description={diff.error} />}
            <div className="kcb-diff">
                <div className="kcb-diff-col">
                    <div className="kcb-diff-head"><span>before</span><span>v{diff.data?.before_version ?? '—'}</span></div>
                    <pre className="kcb-diff-body">{diff.data?.before || '（无内容）'}</pre>
                </div>
                <div className="kcb-diff-col">
                    <div className="kcb-diff-head"><span>after</span><span>v{diff.data?.after_version ?? review.version ?? '—'}</span></div>
                    <pre className="kcb-diff-body">{diff.data?.after || '（无内容）'}</pre>
                </div>
            </div>
            <p className="kcb-hint">来自 GET /knowledge-workspace/reviews/{'{id}'}/diff，并排展示两版真实内容。</p>
        </section>

        <section className="kcb-panel">
            <h3 className="kcb-panel-title">审核决策</h3>
            {error && <Alert type="error" showIcon title={error} />}
            <Input.TextArea
                aria-label="驳回原因 / 审核意见"
                placeholder="驳回原因（驳回时必填）；其他决策可作为审核意见填写"
                rows={3}
                maxLength={500}
                value={comment}
                onChange={e => setComment(e.target.value)}
            />
            <Space wrap className="kcb-decisions">
                {DECISIONS.map(item => <Button
                    key={item.value}
                    type={item.primary ? 'primary' : 'default'}
                    danger={item.danger}
                    disabled={busy}
                    onClick={() => void decide(item.value)}
                >{item.label}</Button>)}
                {busy && <Spin size="small" />}
            </Space>
            <p className="kcb-hint">提交至 POST /knowledge-workspace/reviews/{'{id}'}/decision，body.decision 取契约枚举；提交后刷新队列。</p>
        </section>
    </div>;
}

export function ReviewTab(): JSX.Element {
    const [reviewQuery, setReviewQuery] = useState('');
    const [status, setStatus] = useState('pending');
    const [selected, setSelected] = useState<KnowledgeReview | null>(null);
    // 契约 3.3：默认拉待审核队列；切换状态下拉时 path 变化即改 query 重新拉取。
    const rows = useResource<{ items: KnowledgeReview[] }>(`/knowledge-workspace/reviews?status=${status}`);
    const items = rows.data?.items ?? [];

    const columns: TableColumnsType<KnowledgeReview> = [
        { title: '知识名称', key: 'name', render: (_: unknown, record: KnowledgeReview) => <span className="kcb-name">{reviewName(record)}</span> },
        { title: '来源', key: 'source', render: (_: unknown, record: KnowledgeReview) => record.source || '—' },
        { title: '所属知识库', key: 'kb', render: (_: unknown, record: KnowledgeReview) => kbLabel(record) },
        { title: '提交人', key: 'submitter', render: (_: unknown, record: KnowledgeReview) => record.submitter || '—' },
        { title: '审核状态', key: 'status', render: (_: unknown, record: KnowledgeReview) => <StatusLabel status={record.status}>{statusLabel(record.status)}</StatusLabel> },
        { title: '提交时间', key: 'created_at', render: (_: unknown, record: KnowledgeReview) => formatTime(record.created_at) },
        { title: '操作', key: 'action', render: (_: unknown, record: KnowledgeReview) => <Button type="link" onClick={() => setSelected(record)}>审核</Button> },
    ];

    const visible = items.filter(item => [reviewName(item), item.submitter, item.source, kbLabel(item)]
        .some(value => value?.toLowerCase().includes(reviewQuery.trim().toLowerCase())));
    return <div className="kcb-review kd-stack">
        <KnowledgeMetrics items={[
            { label: '待审核数', value: status === 'pending' && rows.data ? items.length : '—' },
            { label: '本周已通过', value: 128, demo: true },
            { label: '本周已驳回', value: 8, demo: true },
            { label: '平均审核时长', value: '3.6 h', demo: true },
            { label: '待发布', value: 14, demo: true },
        ]} />
        <div className={selected ? 'kd-review-grid has-detail' : 'kd-review-grid'}>
            <aside className="kd-panel kd-review-filters">
                <h2>{t('审核筛选')}</h2>
                {STATUS_OPTIONS.map(option => <button type="button" key={option.value} aria-pressed={status === option.value}
                    onClick={() => { setStatus(option.value); setSelected(null); }}>{t(option.label)}</button>)}
            </aside>
            <section className="kd-panel">
                <div className="kd-heading">
                    <SearchField allowClear placeholder={t('搜索知识名称、提交人')} value={reviewQuery} onChange={event => setReviewQuery(event.target.value)} />
                    <Button onClick={rows.refresh} disabled={rows.loading}>{t('刷新')}</Button>
                </div>
                {rows.error && <Alert type="error" showIcon title="待审核队列加载失败" description={rows.error} action={<Button size="small" onClick={rows.refresh}>重试</Button>} />}
                <Spin spinning={rows.loading}>
                    {items.length === 0 && !rows.loading && !rows.error
                        ? <Empty description="暂无待审核内容" />
                        : <Table<KnowledgeReview>
                            rowKey="id"
                            dataSource={visible}
                            columns={columns}
                            pagination={{ pageSize: 6, showSizeChanger: false }}
                            rowClassName={record => record.id === selected?.id ? 'kd-review-selected' : ''}
                            scroll={{ x: 'max-content' }}
                        />}
                </Spin>
            </section>
            {selected && <aside className="kd-panel kd-review-detail">
                <ReviewDetail review={selected} onBack={() => setSelected(null)} onDecided={() => { setSelected(null); rows.refresh(); }} />
            </aside>}
        </div>
    </div>;
}
