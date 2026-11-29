import type { JSX } from 'react';
import { Alert, Button, Empty, Spin } from 'antd';
import { useResource } from '../../shared/components/ui';
import './knowledge-tabs-b.css';

// 类型全部在本文件内本地定义，不修改 client.ts（施工契约 4.3）。
// 契约 3.4：GET /knowledge-workspace/analytics/overview 响应形状，字段全部为真实聚合。
type LibraryUsage = {
    kb_id: string;
    name: string;
    document_count: number;
};
type AnalyticsOverview = {
    document_total: number;
    chunk_total: number;
    task_success_rate: number | null;
    library_usage: LibraryUsage[];
    pending_metrics: string[];
};

// 契约 3.4 的 pending_metrics 字段 → 中文标签；值恒为 null，只显示 —。
const PENDING_LABELS: Record<string, string> = {
    hit_rate: '检索命中率',
    avg_latency: '平均耗时',
    no_result_rate: '无结果率',
};
const PENDING_KEYS = ['hit_rate', 'avg_latency', 'no_result_rate'];

function formatCount(value: number | null | undefined): string {
    return value == null ? '—' : value.toLocaleString('zh-CN');
}
// 仅做显示格式化，不生成任何数值：0~1 视为比率，>1 视为百分数。
function formatRate(value: number | null | undefined): string {
    if (value == null) return '—';
    return value <= 1 ? `${(value * 100).toFixed(1)}%` : `${value.toFixed(1)}%`;
}

function MetricCard({ label, value, hint }: { label: string; value: string; hint: string }): JSX.Element {
    return <div className="kcb-metric">
        <span className="kcb-metric-label">{label}</span>
        <strong className="kcb-metric-value">{value}</strong>
        <small className="kcb-metric-hint">{hint}</small>
    </div>;
}

export function AnalyticsTab(): JSX.Element {
    const overview = useResource<AnalyticsOverview>('/knowledge-workspace/analytics/overview');
    const data = overview.data;
    const usage = data?.library_usage ?? [];
    const maxCount = usage.reduce((max, item) => Math.max(max, item.document_count || 0), 0);
    // 后端未提供时用契约字段名占位，值仍恒为 —，不编造任何指标数值。
    const pending = data?.pending_metrics?.length ? data.pending_metrics : PENDING_KEYS;

    return <div className="kcb-analytics">
        <div className="kcb-toolbar">
            <div className="kcb-toolbar-title">
                <h2>知识分析</h2>
                <p>来自真实表聚合的度量；未埋点指标明确标注阶段二</p>
            </div>
            <Button onClick={overview.refresh} disabled={overview.loading}>刷新</Button>
        </div>
        {overview.error && <Alert type="error" showIcon title="分析概览加载失败" description={overview.error} action={<Button size="small" onClick={overview.refresh}>重试</Button>} />}
        <Spin spinning={overview.loading}>
            <div className="kcb-metrics">
                <MetricCard label="文档总量" value={formatCount(data?.document_total)} hint="knowledge_documents 真实聚合" />
                <MetricCard label="分块总量" value={formatCount(data?.chunk_total)} hint="knowledge_chunks 真实聚合" />
                <MetricCard label="任务成功率" value={formatRate(data?.task_success_rate)} hint="knowledge_tasks 真实聚合" />
                <div className="kcb-metric kcb-metric-usage">
                    <span className="kcb-metric-label">知识库使用分布</span>
                    {usage.length === 0
                        ? <Empty description="暂无数据" />
                        : <ul className="kcb-usage-list">
                            {usage.map(item => <li className="kcb-usage-row" key={item.kb_id || item.name}>
                                <div className="kcb-usage-head">
                                    <span className="kcb-usage-name">{item.name || item.kb_id || '—'}</span>
                                    <span className="kcb-usage-count">{formatCount(item.document_count)}</span>
                                </div>
                                <div className="kcb-usage-track">
                                    <div className="kcb-usage-bar" style={{ width: maxCount > 0 ? `${((item.document_count || 0) / maxCount) * 100}%` : '0%' }} />
                                </div>
                            </li>)}
                        </ul>}
                    <small className="kcb-metric-hint">横条宽度按 document_count 相对最大值计算，来自真实聚合</small>
                </div>
            </div>

            <section className="kcb-pending">
                <h2 className="kcb-pending-title">待埋点：检索命中率 / 平均耗时 / 无结果率（阶段二）</h2>
                <p className="kcb-pending-desc">以下指标本阶段无埋点数据（后端不返回，值为 null），统一显示「—」；阶段二接入检索日志后开放，不展示任何估算值。</p>
                <div className="kcb-pending-grid">
                    {pending.map(key => <div className="kcb-pending-card" key={key}>
                        <span className="kcb-pending-label">{PENDING_LABELS[key] || key}</span>
                        <strong className="kcb-pending-value">—</strong>
                        <small className="kcb-pending-tag">阶段二 · 待埋点</small>
                    </div>)}
                </div>
            </section>
        </Spin>
    </div>;
}
