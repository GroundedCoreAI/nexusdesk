import { PublishedRehearsal } from '../service-apps/experience/Simulation';
import { useRef, useState } from 'react';
import { Button, Input } from 'antd';
import {
  AppstoreFilled,
  ArrowRightOutlined,
  AuditOutlined,
  BarChartOutlined,
  BookFilled,
  CarryOutFilled,
  CheckCircleFilled,
  CheckSquareFilled,
  ClockCircleFilled,
  DatabaseFilled,
  ExclamationCircleFilled,
  FundFilled,
  HomeOutlined,
  SafetyCertificateFilled,
  SendOutlined,
  SettingFilled,
  SettingOutlined,
} from '@ant-design/icons';
import { useTranslation } from 'react-i18next';
import { useAccess, useResource } from '../../shared/components/ui';
import './enterprise.css';

type SeriesKey = 'workspace' | 'application' | 'other';
type Metrics = {
  runs: number;
  success: number | null;
  duration: number | null;
  tokens: number | null;
  measured: number;
};
type Dashboard = {
  updated: string;
  business: string;
  workspace: string;
  current: Metrics;
  previous: Metrics;
  days: (Metrics & { day: string; active: number; workspace: number; application: number })[];
  agents: { total: number; enabled: number; busy: number; waiting: number; queued: number };
  todos: Record<string, number>;
  workers: { alive: number; expected: number } | null;
  gateway_ms: number | null;
};

const destinations = {
  pending: 'team-tasks', approved: 'team-tasks', returned: 'team-tasks',
  approvals: 'approvals', tickets: 'tickets', handoff: 'handoff',
};

const SHORTCUTS = [
  { key: 'appCenter', icon: <AppstoreFilled />, tint: 'blue', target: 'service-apps' },
  { key: 'taskCenter', icon: <CarryOutFilled />, tint: 'blue', target: 'team-tasks' },
  { key: 'knowledge', icon: <BookFilled />, tint: 'blue', target: 'knowledge' },
  { key: 'analytics', icon: <FundFilled />, tint: 'blue', target: 'observability' },
  { key: 'approval', icon: <CheckSquareFilled />, tint: 'orange', target: 'approvals' },
  { key: 'settings', icon: <SettingFilled />, tint: 'teal', target: 'system-settings' },
] as const;

const SERIES_META: { key: SeriesKey; colorVar: string }[] = [
  { key: 'workspace', colorVar: 'var(--sk-blue)' },
  { key: 'application', colorVar: 'var(--sk-accent-purple)' },
  { key: 'other', colorVar: 'var(--sk-accent-orange)' },
];

function linePath(values: number[], width: number, height: number, max: number) {
  return values.map((value, index) =>
    `${index ? 'L' : 'M'}${index * width / (values.length - 1)},${height * (1 - value / max)}`
  ).join(' ');
}

function Sparkline({ values, tone }: { values: number[]; tone: string }) {
  const width = 84;
  const height = 30;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = Math.max(max - min, 1);
  const points = values.map((value, index) =>
    `${((index / (values.length - 1)) * width).toFixed(1)},${(height - ((value - min) / span) * (height - 4) - 2).toFixed(1)}`,
  ).join(' ');
  return (
    <svg className={`ep-spark tone-${tone}`} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden="true">
      <polyline points={points} />
    </svg>
  );
}

export function EnterpriseWorkspacePage({ onNavigate, visible, onAskAssistant }: {
  onNavigate: (id: string) => void;
  visible: (id: string) => boolean;
  onAskAssistant?: (text: string) => void;
}) {
  const { t } = useTranslation();
  const { permissions } = useAccess();
  const canReport = permissions.includes('observability.read');
  const { data: raw, error, refresh } = useResource<Dashboard>(canReport ? '/enterprise/overview' : null, 60000);
  const [filter, setFilter] = useState<'all' | SeriesKey>('all');
  const [activeDay, setActiveDay] = useState(6);
  const [draft, setDraft] = useState('');
  const plotRef = useRef<HTMLDivElement | null>(null);
  if (!canReport) {
    const links = [
      {target: 'conversations', label: t('会话工作台')},
      {target: 'tickets', label: t('服务工单')},
      {target: 'handoff', label: t('人工协同')},
      {target: 'business-analytics', label: t('数据分析')},
      ...SHORTCUTS.map(({target,key}) => ({target,label:t(`enterprise.shortcut.${key}`)})),
    ].filter(item => visible(item.target));
    return <div className="enterprise-page">
      <PublishedRehearsal permissions={permissions} />
      <section className="ui-card-surface ep-panel ep-shortcuts">
        <h2 className="ep-panel-title">{t('enterprise.shortcuts.title')}</h2>
        <div className="ep-shortcut-grid">
          {links.map(({target,label}) => <button type="button" key={target} className="ep-shortcut"
            onClick={() => onNavigate(target)}>{label}<ArrowRightOutlined /></button>)}
        </div>
        {!links.length && !permissions.some(code => code.startsWith('application.simulation.')) && <p>{t('workspaceAuthorization.menuDenied')}</p>}
      </section>
    </div>;
  }
  if (error) return <div role="alert">{error} <Button onClick={refresh}>{t('managed.retry')}</Button></div>;
  if (!raw) return <div role="status">{t('managed.loading')}</div>;

  const { days, current, previous, workers, agents } = raw;
  const visibleSeries = SERIES_META.filter(item => filter === 'all' || item.key === filter);
  const series = {
    workspace: days.map(day => day.workspace),
    application: days.map(day => day.application),
    other: days.map(day => day.runs - day.workspace - day.application),
  };
  const todos = Object.entries(destinations)
    .filter(([key, target]) => visible(target) && raw.todos[key] != null)
    .map(([key, target]) => ({ key, target, count: raw.todos[key] }));
  const pending = todos.reduce((sum, item) => sum + item.count, 0);
  const metrics = (['runs', 'success', 'duration', 'tokens'] as const).map((key, i) => {
    const value = current[key];
    const baseline = previous[key];
    const change = value == null || !baseline ? null : (value / baseline - 1) * 100;
    const samples = days.map(day => day[key]);
    return {
      key, tone: ['blue', 'green', 'orange', 'blue'][i],
      value: value == null ? '—' : value.toLocaleString() + (key === 'success' ? '%' : key === 'duration' ? ' s' : ''),
      delta: change == null ? '—' : `${change > 0 ? '+' : ''}${change.toFixed(1)}%`,
      spark: samples.every((n): n is number => n != null) ? samples : null,
    };
  });
  const data = {
    metrics, series, days: days.map(day => day.day.slice(5)),
    seriesMax: Math.max(3, Math.ceil(Math.max(...visibleSeries.flatMap(item => series[item.key])) / 3) * 3),
    agents: {
      ...agents,
      rate: agents.total ? Math.round(100 * agents.enabled / agents.total) : 0,
      idle: agents.total - agents.busy - agents.waiting,
      trend: days.map(day => day.active),
    },
  };
  const degraded = workers && workers.alive < workers.expected;
  const chartWidth = 560;
  const chartHeight = 190;
  function pickDay(event: React.MouseEvent) {
    const rect = plotRef.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return;
    const ratio = Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1);
    setActiveDay(Math.round(ratio * (data.days.length - 1)));
  }

  const trendMax = Math.max(1, ...data.agents.trend);

  return <div className="enterprise-page">
      <PublishedRehearsal permissions={permissions} />
    <section className="ep-hero">
      <div className="ep-hero-copy">
        <span className="ep-hero-badge">{t('enterprise.hero.badge')}</span>
        <h1 className="ep-hero-title">{t('enterprise.hero.title')}</h1>
        <p className="ep-hero-sub">{raw.business} / {raw.workspace} · {days[0].day} – {days[6].day} (UTC+8) · {t('enterprise.live.updated')} {new Date(raw.updated).toLocaleTimeString()}</p>
      </div>
      <Button type="text" className="ep-hero-more" onClick={refresh}>{t('enterprise.live.refresh')}<ArrowRightOutlined /></Button>
      <div className="ep-hero-art" aria-hidden="true"><img src="/assets/enterprise/hero-city.svg" alt="" /></div>
    </section>

    <div className="ep-metrics">
      {data.metrics.map(metric => <article key={metric.key} className={`ep-metric tone-${metric.tone}`}>
        <span className="ep-metric-icon"><MetricIcon metricKey={metric.key} tone={metric.tone} /></span>
        <div className="ep-metric-copy">
          <small className="ep-metric-label">{t(`enterprise.live.${metric.key}`)}</small>
          <strong className="ep-metric-value">{metric.value}</strong>
          <em className="ep-metric-delta">{t('enterprise.live.compare')} {metric.delta}</em>
          {metric.key === 'tokens' && <small>{t('enterprise.live.samples')} {current.measured}/{current.runs}</small>}
        </div>
        {metric.spark && <Sparkline values={metric.spark} tone={metric.tone} />}
      </article>)}
      <article className="ep-metric tone-red">
        <span className="ep-metric-icon"><ExclamationCircleFilled /></span>
        <div className="ep-metric-copy">
          <small className="ep-metric-label">{t('enterprise.metric.pending')}</small>
          <strong className="ep-metric-value">{todos.length ? pending : '—'}</strong>
          <em className="ep-metric-meta">{t('enterprise.live.now')}</em>
        </div>
      </article>
    </div>

    <div className="ep-row-main">
      <section className="ui-card-surface ep-panel ep-overview" aria-label={t('enterprise.live.chart')}>
        <header className="ep-panel-head">
          <h2 className="ep-panel-title">{t('enterprise.live.chart')}</h2>
          {visible('service-apps') && <Button onClick={() => onNavigate('service-apps')} type="link" size="small" className="ep-link">{t('enterprise.overview.all')}<ArrowRightOutlined /></Button>}
        </header>
        <div className="ep-pills" role="tablist" aria-label={t('enterprise.filter.label')}>
          {(['all', 'workspace', 'application', 'other'] as const).map(key => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              className={`ep-pill ${filter === key ? 'is-active' : ''}`}
              onClick={() => setFilter(key)}
            >
              {key === 'all' ? t('enterprise.filter.all') : t(`enterprise.live.${key}`)}
            </button>
          ))}
        </div>
        <div className="ep-chart">
          <ul className="ep-chart-axis">
            {[3, 2, 1, 0].map(i => <li key={i}>{data.seriesMax / 3 * i}</li>)}
          </ul>
          <div className="ep-plot" ref={plotRef} onMouseMove={pickDay} onMouseLeave={() => setActiveDay(6)}>
            <div className="ep-legend">
              {visibleSeries.map(item => (
                <span key={item.key}><i style={{ background: item.colorVar }} />{t(`enterprise.live.${item.key}`)}</span>
              ))}
            </div>
            <svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} preserveAspectRatio="none" aria-hidden="true">
              {[0, 1, 2, 3].map(row => <line
                key={row}
                x1="0"
                x2={chartWidth}
                y1={(chartHeight / 3) * row}
                y2={(chartHeight / 3) * row}
                className="ep-grid-line"
              />)}
              {visibleSeries.map(item => (
                <path key={item.key} d={linePath(data.series[item.key], chartWidth, chartHeight, data.seriesMax)} style={{ stroke: item.colorVar }} />
              ))}
              {visibleSeries.map(item => data.series[item.key].map((value, i) => (
                <circle
                  key={`${item.key}-pt-${i}`}
                  cx={(i / (data.days.length - 1)) * chartWidth}
                  cy={chartHeight - (value / data.seriesMax) * chartHeight}
                  r="3"
                  style={{ fill: item.colorVar }}
                />
              )))}
              <line
                x1={(activeDay / (data.days.length - 1)) * chartWidth}
                x2={(activeDay / (data.days.length - 1)) * chartWidth}
                y1="0"
                y2={chartHeight}
                className="ep-cursor-line"
              />
            </svg>
            <div className="ep-tooltip" style={{ transform: `translate(-${activeDay / (data.days.length - 1) * 100}%, -50%)`, left: `${(activeDay / (data.days.length - 1)) * 100}%` }}>
              <b className="ep-tooltip-day">{data.days[activeDay]}</b>
              {visibleSeries.map(item => (
                <span key={item.key} className="ep-tooltip-row">
                  <i style={{ background: item.colorVar }} />
                  {t(`enterprise.live.${item.key}`)} {data.series[item.key][activeDay].toLocaleString()}
                </span>
              ))}
            </div>
          </div>
        </div>
        <ul className="ep-chart-days">
          {data.days.map(day => <li key={day}>{day}</li>)}
        </ul>
      </section>

      <section className="ui-card-surface ep-panel ep-agents" aria-label={t('enterprise.agents.title')}>
          <header className="ep-panel-head">
            <h2 className="ep-panel-title">{t('enterprise.agents.title')}</h2>
          {visible('employees') && <Button onClick={() => onNavigate('employees')} type="link" size="small" className="ep-link">{t('enterprise.agents.viewAll')}<ArrowRightOutlined /></Button>}
          </header>
          <div className="ep-agents-body">
            <div className="ep-ring" style={{ ['--pct' as string]: `${data.agents.rate * 3.6}deg` }}>
              <span className="ep-ring-value">{agents.total ? data.agents.rate + "%" : "—"}</span>
              <small className="ep-ring-label">{t('enterprise.live.rate')}</small>
            </div>
            <ul className="ep-agent-stats">
              <li><i className="ep-dot dot-green" /><span className="ep-agent-name">{t('enterprise.live.idle')}</span><b className="ep-agent-count">{data.agents.idle}</b></li>
              <li><i className="ep-dot dot-orange" /><span className="ep-agent-name">{t('enterprise.agents.busy')}</span><b className="ep-agent-count">{data.agents.busy}</b></li>
              <li><i className="ep-dot dot-red" /><span className="ep-agent-name">{t('enterprise.live.waiting')}</span><b className="ep-agent-count">{data.agents.waiting}</b></li>
            </ul>
          </div>
          <div className="ep-trend">
            <small className="ep-trend-label">{t('enterprise.live.active')}</small>
            <div className="ep-trend-bars" role="img" aria-label={data.agents.trend.map((n, i) => data.days[i] + " · " + n).join(", ")}>
              {data.agents.trend.map((value, index) => (
                <i key={index} title={data.days[index] + " · " + value} style={{ height: `${(value / trendMax) * 100}%` }} />
              ))}
            </div>
          </div>
        </section>

        <section className="ui-card-surface ep-panel ep-shortcuts" aria-label={t('enterprise.shortcuts.title')}>
          <header className="ep-panel-head"><h2 className="ep-panel-title">{t('enterprise.shortcuts.title')}</h2></header>
          <div className="ep-shortcut-grid">
            {SHORTCUTS.filter(item => visible(item.target) && (item.key !== 'approval' || raw.todos.approvals != null)).map(item => (
              <button
                key={item.key}
                type="button"
                className="ep-shortcut"
                onClick={() => onNavigate(item.target)}
              >
                <span className={`ep-shortcut-icon tint-${item.tint}`}>{item.icon}</span>
                <span>{t(`enterprise.shortcut.${item.key}`)}</span>
              </button>
            ))}
          </div>
        </section>
    </div>

    <div className="ep-row-bottom">
      <section className="ui-card-surface ep-panel ep-todo" aria-label={t('enterprise.todo.title')}>
        <header className="ep-panel-head">
          <h2 className="ep-panel-title">{t('enterprise.todo.title')}</h2>

        </header>
        <ul className="ep-todo-list">
          {todos.filter(item => item.count > 0).map(todo => <li key={todo.key}>
            <Button type="link" onClick={() => onNavigate(todo.target)}>{t(`enterprise.live.${todo.key}`)}</Button>
            <b>{todo.count.toLocaleString()}</b>
          </li>)}
          {!pending && <li>{todos.length ? t('enterprise.live.empty') : '—'}</li>}
        </ul>
      </section>

      <section className="ui-card-surface ep-panel ep-health" aria-label={t('enterprise.health.title')}>
        <header className="ep-panel-head">
          <h2 className="ep-panel-title">{t('enterprise.health.title')}</h2>
          {visible('observability') && <Button onClick={() => onNavigate('observability')} type="link" size="small" className="ep-link">{t('enterprise.health.detail')}<ArrowRightOutlined /></Button>}
        </header>
        <div className="ep-health-body">
          <div className="ep-health-status">
            {degraded ? <ExclamationCircleFilled style={{ color: 'var(--sk-accent-orange)' }} />
              : <span className="ep-health-shield"><SafetyCertificateFilled /></span>}
            <div>
              <b>{degraded ? t('enterprise.live.degraded') : t('enterprise.live.connected')}</b>
              <small className="ep-health-desc">{t('enterprise.live.workers')} {workers ? `${workers.alive}/${workers.expected}` : '—'}</small>
            </div>
          </div>
          <div className="ep-health-stats">
            <div><strong className="ep-health-value">{agents.queued}</strong><small className="ep-health-label">{t('enterprise.live.queue')}</small></div>
            <div><strong className="ep-health-value">{raw.gateway_ms == null ? '—' : Math.round(raw.gateway_ms) + ' ms'}</strong><small className="ep-health-label">{t('enterprise.live.gateway')}</small></div>
          </div>
        </div>
      </section>

      {onAskAssistant && <section className="ui-card-surface ep-panel ep-assistant" aria-label={t('enterprise.live.assistant')}>
        <header className="ep-panel-head">
          <h2 className="ep-panel-title">{t('enterprise.live.assistant')}</h2>

        </header>
        <div className="ep-assistant-body">
          <span className="ep-assistant-face"><img src="/assets/skills/skill-guide-robot.png" alt="" /></span>
          <div className="ep-assistant-bubble">
            <p className="ep-assistant-text">{t('enterprise.assistant.item3')}</p>
          </div>
        </div>
        <form className="ep-assistant-form" onSubmit={event => { event.preventDefault(); if (draft.trim()) { onAskAssistant(draft.trim()); setDraft(''); } }}>
          <Input variant="borderless" value={draft} onChange={event => setDraft(event.target.value)} placeholder={t('enterprise.assistant.placeholder')} />
          <Button type="primary" shape="circle" htmlType="submit" icon={<SendOutlined />} aria-label={t('enterprise.assistant.send')} />
        </form>
      </section>}
    </div>
  </div>;
}

function MetricIcon({ metricKey, tone }: { metricKey: string; tone: string }) {
  if (metricKey === 'runs') return <DatabaseFilled />;
  if (tone === 'green') return <CheckCircleFilled />;
  if (tone === 'orange') return <ClockCircleFilled />;
  return <BarChartOutlined />;
}

const PLACEHOLDER_META = {
  finance: { icon: <AuditOutlined />, tint: 'purple' },
  sales: { icon: <BarChartOutlined />, tint: 'orange' },
  development: { icon: <SettingOutlined />, tint: 'teal' },
} as const;

/** Stand-in page for business spaces that are not onboarded yet. */
export function SpacePlaceholderPage({ kind }: { kind: 'finance' | 'sales' | 'development' }) {
  const { t } = useTranslation();
  const meta = PLACEHOLDER_META[kind];
  return <div className="enterprise-page">
    <section className="ui-card-surface ep-panel ep-coming">
      <span className={`ep-coming-icon tint-${meta.tint}`}>{meta.icon}</span>
      <h1 className="ep-coming-title">{t('enterprise.coming.title {{v0}}', { v0: t(`enterprise.filter.${kind === 'development' ? 'research' : kind}`) })}</h1>
      <p className="ep-coming-desc">{t('enterprise.coming.desc')}</p>
      <Button type="primary" icon={<HomeOutlined />} onClick={() => { window.location.hash = '#/enterprise'; }}>
        {t('enterprise.coming.back')}
      </Button>
    </section>
  </div>;
}
