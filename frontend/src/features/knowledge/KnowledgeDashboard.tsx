import { AppstoreOutlined, BarChartOutlined, CheckCircleOutlined, ClockCircleOutlined, FileSearchOutlined, WarningOutlined } from '@ant-design/icons';
import { Tag } from 'antd';
import type { ReactNode } from 'react';
import { t } from '../../i18n';
import './knowledge-dashboard.css';

const icons = [<AppstoreOutlined />, <CheckCircleOutlined />, <FileSearchOutlined />, <WarningOutlined />, <BarChartOutlined />, <ClockCircleOutlined />];

export interface KnowledgeMetric {
    label: string;
    value: ReactNode;
    demo?: boolean;
}

export function KnowledgeMetrics({ items }: { items: KnowledgeMetric[] }) {
    return <div className="kd-metrics">
        {items.map(({ label, value, demo }, index) => <div className="kd-metric ui-card-metric" key={label}>
            <span className={`kd-icon kd-tone-${index % icons.length}`} aria-hidden>{icons[index % icons.length]}</span>
            <div><strong>{value}</strong><div className="kd-muted">{t(label)}</div></div>
            {demo && <DemoTag />}
        </div>)}
    </div>;
}

export function DemoTag() { return <Tag color="blue" className="kd-demo">{t('演示数据')}</Tag>; }

const series = [28, 33, 38, 34, 44, 48, 42, 53, 58, 55, 64, 69];
const hit = [45, 57, 61, 54, 57, 62, 73, 71, 62, 74, 77, 74];

export function KnowledgeTrend({ title, data, className }: {
    title: string;
    data?: { calls: number; hits: number }[];
    className?: string;
}) {
    const max = Math.max(1, ...(data ?? []).map(day => day.calls));
    const bars = data?.map(day => day.calls / max * 100) ?? series;
    const points = data?.map(day => day.calls ? day.hits / day.calls * 100 : 0) ?? hit;
    return <section className={'kd-panel' + (className ? ' ' + className : '')}>
        <header className="kd-heading"><h2>{t(title)}</h2>{!data && <DemoTag />}</header>
        <div className="kd-legend"><span>{t('知识调用量')}</span><span>{t('知识命中率')}</span></div>
        <div className="kd-plot" aria-hidden>
            {bars.map((value, i) => <span key={i} style={{ height: `${value}%`, width: data ? Math.min(5, 68 / bars.length) + '%' : undefined }} />)}
            <svg viewBox="0 0 120 100" preserveAspectRatio="none">
                <polyline points={points.map((value, i) => `${(i + 0.5) * 120 / points.length},${100 - value}`).join(' ')} fill="none" stroke="#9254ff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
            </svg>
        </div>
    </section>;
}
