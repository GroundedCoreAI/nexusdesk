import type { JSX } from 'react';
import { Alert, Button, Empty, Spin } from 'antd';
import { number, t } from '../../i18n';
import { useResource } from '../../shared/components/ui';
import { DemoTag, KnowledgeMetrics, KnowledgeTrend } from './KnowledgeDashboard';

interface AnalyticsOverview {
    document_total: number;
    chunk_total: number;
    task_success_rate: number | null;
    library_usage: { kb_id: string; name: string; document_count: number }[];
}

const gaps = [
    ['退换政策相关问题', 42], ['产品兼容性问题', 35], ['物流异常处理', 28],
    ['售后维修政策', 21], ['会员权益说明', 15],
] as const;
const agents = [['AI 客服', '62.5K'], ['AI 销售', '28.7K'], ['AI 办公助手', '18.9K'], ['AI 技术助手', '12.4K']] as const;
const quality = [['需优化知识', 24], ['长期未更新', 56], ['存在冲突', 8], ['低使用知识', 73]] as const;

export function AnalyticsTab(): JSX.Element {
    const overview = useResource<AnalyticsOverview>('/knowledge-workspace/analytics/overview');
    const data = overview.data;
    const usage = [...(data?.library_usage ?? [])].sort((a, b) => b.document_count - a.document_count).slice(0, 5);
    return <div className="kcb-analytics kd-stack">
        <div className="kd-heading"><h2>{t('知识分析')}</h2><Button onClick={overview.refresh} disabled={overview.loading}>{t('刷新')}</Button></div>
        {overview.error && <Alert type="error" showIcon title={t('分析概览加载失败')} description={overview.error} />}
        <Spin spinning={overview.loading}>
            <div className="kd-stack">
                <KnowledgeMetrics items={[
                    { label: '文档总数', value: data?.document_total == null ? '—' : number(data.document_total) },
                    { label: '分片数', value: data?.chunk_total == null ? '—' : number(data.chunk_total) },
                    { label: '知识调用量', value: '156.8K', demo: true },
                    { label: '检索成功率', value: '96.2%', demo: true },
                    { label: '知识命中率', value: '92.7%', demo: true },
                    { label: '未命中问题', value: 126, demo: true },
                ]} />
                <div className="kd-analytics-grid">
                    <KnowledgeTrend title="知识调用趋势" />
                    <section className="kd-panel">
                        <header className="kd-heading"><h2>{t('知识覆盖率')}</h2><DemoTag /></header>
                        <div className="kd-coverage"><div className="kd-donut"><strong>94.1%</strong></div>
                            <ul><li>{t('已覆盖')} 94.1%</li><li>{t('部分覆盖')} 4.2%</li><li>{t('未覆盖')} 1.7%</li></ul>
                        </div>
                    </section>
                    <section className="kd-panel"><header className="kd-heading"><h2>{t('知识缺口分析')}</h2><DemoTag /></header>
                        <ul className="kd-data-list kd-bars">{gaps.map(([label, count]) => <li key={label}><span>{t(label)}</span><i aria-hidden style={{ width: count * 2 + '%' }} /><strong>{count}</strong></li>)}</ul>
                    </section>
                </div>
                <div className="kd-analytics-grid kd-analytics-bottom">
                    <section className="kd-panel"><header className="kd-heading"><h2>{t('知识库使用排行')}</h2><span>{t('文档数')}</span></header>
                        {usage.length ? <ol className="kd-data-list">{usage.map((item, i) => <li key={item.kb_id}><span>{i + 1}. {item.name}</span><strong>{number(item.document_count)}</strong></li>)}</ol>
                            : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t('暂无数据')} />}
                    </section>
                    <section className="kd-panel"><header className="kd-heading"><h2>{t('AI 员工知识使用分析')}</h2><DemoTag /></header>
                        <ul className="kd-data-list">{agents.map(([label, count]) => <li key={label}><span>{t(label)}</span><strong>{count}</strong></li>)}</ul>
                    </section>
                    <section className="kd-panel"><header className="kd-heading"><h2>{t('知识质量分析')}</h2><DemoTag /></header>
                        <ul className="kd-data-list">{quality.map(([label, count]) => <li key={label}><span>{t(label)}</span><strong>{count}</strong></li>)}</ul>
                    </section>
                </div>
            </div>
        </Spin>
    </div>;
}
