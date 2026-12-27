import { useState } from 'react';
import dayjs from 'dayjs';
import { DatePicker, Segmented, Spin } from 'antd';
import { CheckCircleOutlined, ClockCircleOutlined, MessageOutlined, WarningOutlined } from '@ant-design/icons';
import { t } from '../../i18n/index';
import { Alert, Empty, useResource } from '../../shared/components/ui';
import { TrendChart } from '../../shared/components/TrendChart';
import './employee-analysis.css';

interface ActivitySummary {
    total: number;
    completed: number;
    failed: number;
    avg_duration: number | null;
    success_rate: number | null;
    error_rate: number | null;
}

interface ActivityResponse {
    summary: ActivitySummary;
    previous: ActivitySummary;
    /** Percentage change for counts and durations; percentage points for the two rates. */
    deltas: {
        total: number | null;
        avg_duration: number | null;
        success_rate: number | null;
        error_rate: number | null;
    };
    trend: { day: string; total: number; completed: number; failed: number }[];
    window: { start: string; end: string; days: number };
}

const MAX_RANGE_DAYS = 90;
const PRESET_DAYS: Record<string, number> = { last7: 7, last30: 30 };

const percent = (value: number | null) => value === null ? '—' : (value * 100).toFixed(1) + '%';
const seconds = (value: number | null) => value === null ? '—' : value.toFixed(1) + ' s';
const count = (value: number) => value.toLocaleString('en-US');

/**
 * Period-over-period badge. Rising is red and falling is green, matching the
 * Chinese market convention the console uses elsewhere. A metric with no
 * previous baseline renders nothing rather than a fabricated +100%.
 */
function Delta({ value }: { value: number | null }) {
    if (value === null) return null;
    const rising = value > 0;
    const arrow = rising ? '↑' : value < 0 ? '↓' : '→';
    return <small className={rising ? 'is-up' : value < 0 ? 'is-down' : 'is-flat'}>
        {arrow} {value > 0 ? '+' : ''}{value.toFixed(1)}%
    </small>;
}

/**
 * The employee's production analytics: four period KPIs over a dense daily
 * trend. The evaluation view used to share this tab and is gone, so this is the
 * whole of 「运行分析」.
 *
 * Every number comes from `/agents/{id}/activity`, which counts finished runs
 * only (completed + failed, playground excluded) and compares the window with
 * the equally long window immediately before it.
 */
export function EmployeeAnalytics({ agentId }: { agentId: string }) {
    const [range, setRange] = useState('last7');
    const [dates, setDates] = useState<[dayjs.Dayjs, dayjs.Dayjs]>(() => [dayjs().subtract(6, 'day'), dayjs()]);
    const custom = range === 'custom';
    const query = custom
        ? `start=${dates[0].format('YYYY-MM-DD')}&end=${dates[1].format('YYYY-MM-DD')}`
        : `days=${PRESET_DAYS[range] ?? 7}`;
    const overview = useResource<ActivityResponse>(`/agents/${encodeURIComponent(agentId)}/activity?${query}&page=1&page_size=1`);
    const summary = overview.data?.summary;
    const deltas = overview.data?.deltas;
    const empty = !!overview.data && summary?.total === 0;

    const kpis = [
        { key: 'conversations', label: t('employeeAnalysis.conversations'), value: summary ? count(summary.total) : '—', delta: deltas?.total ?? null, Icon: MessageOutlined, tone: 'blue' },
        { key: 'success', label: t('employeeAnalysis.successRate'), value: summary ? percent(summary.success_rate) : '—', delta: deltas?.success_rate ?? null, Icon: CheckCircleOutlined, tone: 'green' },
        { key: 'response', label: t('employeeAnalysis.avgResponse'), value: summary ? seconds(summary.avg_duration) : '—', delta: deltas?.avg_duration ?? null, Icon: ClockCircleOutlined, tone: 'indigo' },
        { key: 'errors', label: t('employeeAnalysis.errorRate'), value: summary ? percent(summary.error_rate) : '—', delta: deltas?.error_rate ?? null, Icon: WarningOutlined, tone: 'red' },
    ];

    return <div className="employee-analysis">
        <div className="employee-analysis-range">
            <span>{t('employeeAnalysis.period')}</span>
            <Segmented aria-label={t('employeeAnalysis.period')} value={range} onChange={value => {
                setRange(String(value));
                if (value !== 'custom') {
                    const days = PRESET_DAYS[String(value)] ?? 7;
                    setDates([dayjs().subtract(days - 1, 'day'), dayjs()]);
                }
            }} options={[
                { label: t('employeeDetail.last7'), value: 'last7' },
                { label: t('employeeDetail.last30'), value: 'last30' },
                { label: t('employeeAnalysis.custom'), value: 'custom' },
            ]} />
            {custom && <DatePicker.RangePicker
                value={dates}
                allowClear={false}
                disabledDate={current => current > dayjs().endOf('day')
                    || current < dayjs().subtract(MAX_RANGE_DAYS - 1, 'day').startOf('day')}
                onChange={value => { if (value?.[0] && value[1]) setDates([value[0], value[1]]); }} />}
        </div>
        <Alert error={overview.error} />
        <Spin spinning={overview.loading}>
            {/* antd wraps children in a block `.ant-spin-container`, so the outer
                grid gap never reaches these two blocks. They carry their own. */}
            <div className="employee-analysis-body">
                <div className="employee-analysis-kpis">
                    {kpis.map(({ key, label, value, delta, Icon, tone }) => <article key={key} className="employee-analysis-kpi">
                        <span className={`employee-analysis-kpi-icon tone-${tone}`} aria-hidden="true"><Icon /></span>
                        <div className="employee-analysis-kpi-body">
                            <span className="employee-analysis-kpi-label">{label}</span>
                            <strong>{value}</strong>
                            <Delta value={delta} />
                        </div>
                    </article>)}
                </div>
                <section className="employee-analysis-panel">
                    <h2>{t('employeeAnalysis.trend')}</h2>
                    {empty
                        ? <Empty>{t('employeeAnalysis.empty')}</Empty>
                        : <TrendChart
                            ariaLabel={t('employeeAnalysis.trend')}
                            whole
                            points={(overview.data?.trend ?? []).map(point => ({ label: point.day.slice(5), value: point.total }))} />}
                </section>
            </div>
        </Spin>
    </div>;
}
