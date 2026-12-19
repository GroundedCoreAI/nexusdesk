import { MenuVisibility } from '../../app/menuAccess';
import { useContext, useState } from 'react';
import { Button, Input, Segmented, Tooltip } from 'antd';
import {
  ArrowRightOutlined,
  BarChartOutlined,
  AppstoreFilled, CustomerServiceFilled, RobotFilled, FileTextFilled,
  CheckCircleFilled,
  ClockCircleOutlined,
  MessageOutlined,
  MessageFilled,
  SendOutlined,
  PieChartFilled,
} from '@ant-design/icons';
import { useTranslation } from 'react-i18next';
import type { AgentCounts } from '../conversations/AgentStatsPage';
import { useAccess, useResource } from '../../shared/components/ui';
import './overview.css';

interface Overview {
  bot: number; waiting: number; human: number; closed: number;
  pending: number; approvals: number; approval_id?: string;
  trend: { day: string; chats: number; tickets: number }[];
}

export function OverviewPage({ onAskAssistant }: { onAskAssistant: (text?: string) => void }) {
  const { t } = useTranslation();
  const visible = useContext(MenuVisibility);
  const { permissions } = useAccess();
  const canReadAgents = permissions.includes('agent.read');
  const canReadTickets = permissions.includes('ticket.read');
  const agents = useResource<AgentCounts>(canReadAgents ? '/agents/counts?customer_only=true' : null, 30000);
  const [range, setRange] = useState('week');
  const [draft, setDraft] = useState('');

  const days = range === 'week' ? 7 : 30;
  const summary = useResource<Overview>(
    `/conversations/overview?days=${days}&offset=${-new Date().getTimezoneOffset()}`, 15000);
  const data = summary.data;
  const trend = data?.trend ?? [];
  const maximum = Math.max(1, ...trend.flatMap(row => [row.chats, row.tickets ?? 0]));
  const step = Math.ceil(maximum / 4);
  const series = [
    { key: 'chats', label: t('overview.legend.conversations'), color: '#3276ff' },
    ...(canReadTickets ? [{ key: 'tickets', label: t('overview.legend.tickets'), color: '#11b99c' }] as const : []),
  ] as const;
  const x = (i: number) => i * 560 / Math.max(1, trend.length - 1);
  const y = (value: number) => 160 - value * 40 / step;
  const format = (value?: number) => value == null ? '—' : value.toLocaleString();
  const metrics = [
    [t('今日接待'), trend.at(-1)?.chats, <MessageFilled />],
    [t('自动服务'), data?.bot, <RobotFilled />],
    [t('人工服务'), data?.human, <CustomerServiceFilled />],
    [t('等待接管'), data?.waiting, <ClockCircleOutlined />],
    ...(canReadTickets ? [[t('待处理工单'), data?.pending, <FileTextFilled />]] as const : []),
  ] as const;
  const agentRows = (agents.data?.items ?? []).filter(row => row.agent_id && row.name).slice(0, 3);
  const states = [
    { key: 'bot', label: t('自动服务'), value: data?.bot },
    { key: 'human', label: t('人工服务'), value: data?.human },
    { key: 'waiting', label: t('等待接管'), value: data?.waiting },
    { key: 'closed', label: t('已关闭'), value: data?.closed },
  ];
  const total = data ? data.bot + data.human + data.closed + data.waiting : 0;
  const colors = ['#347aff', '#14bda6', '#ff9948', '#9770ef'];
  let end = 0;
  const segments = states.map((row, i) => {
    const start = end;
    end += total ? (row.value ?? 0) / total * 100 : 0;
    return colors[i] + ' ' + start + '% ' + end + '%';
  });
  const shortcuts = [
    { key: 'tickets', label: t('服务工单'), icon: <FileTextFilled /> },
    { key: 'conversations', label: t('会话工作台'), icon: <MessageFilled /> },
    { key: 'service-apps', label: t('服务应用'), icon: <AppstoreFilled /> },
    { key: 'handoff', label: t('人工协同'), icon: <CustomerServiceFilled /> },
  ].filter(item => visible(item.key));
  const todos = [
    { page: 'handoff', path: 'handoff?status=waiting', title: t('等待接管'), count: data?.waiting },
    { page: 'tickets', path: 'tickets?status=open', title: t('服务工单'), count: data?.pending },
    { page: 'conversations', path: `conversations/_all?focus=${data?.approval_id}`, title: t('待审批'), count: data?.approvals },
  ].filter(row => row.count && visible(row.page));
  const pending = todos.reduce((sum, item) => sum + (item.count ?? 0), 0);

  return <div className="overview-page">
    {summary.error && <Button onClick={summary.refresh}>{t('加载失败')} · {t('重试')}</Button>}
    <div className="ov-stats">
      {metrics.map(([title, value, icon]) => <article className="ov-metric" key={title}>
        <span>{icon}</span><div>{title}<strong>{format(value)}</strong></div>
      </article>)}
    </div>
    <div className="ov-grid">
      <section className="ov-box ov-trend">
        <div className="ov-chart-head"><h2><BarChartOutlined />{t('overview.summary.title')}</h2>
          <Segmented value={range} onChange={setRange} options={[
            {value:'week', label:t('overview.range.week')},
            {value:'month', label:t('overview.range.month')},
          ]} />
        </div>
        <div className="ov-legend">{series.map(line => <span key={line.key}>
          <i style={{background:line.color}} />{line.label}</span>)}</div>
        <div className="ov-plot">
          {[4,3,2,1,0].map(n => <div className="ov-guide" key={n} style={{bottom:n*25+'%'}}>
            <span>{format(step*n)}</span></div>)}
          <svg viewBox="0 0 560 160" preserveAspectRatio="none" aria-hidden="true">
            {series.map(({key,color}) => {
              const points = trend.map((day,i) => [x(i), y(day[key])].join(',')).join(' ');
              return <g key={key}>
                <linearGradient id={'ov-'+key} x2="0" y2="1">
                  <stop stopColor={color} stopOpacity=".17"/><stop offset="1" stopColor={color} stopOpacity="0"/>
                </linearGradient>
                <polygon points={'0,160 '+points+' 560,160'} fill={'url(#ov-'+key+')'}/>
                <polyline points={points} fill="none" stroke={color} strokeWidth="2.4" vectorEffect="non-scaling-stroke"/>
              </g>;
            })}
          </svg>
          {trend.map((row,i) => <Tooltip key={row.day} title={<>{row.day}{series.map(({key,label}) =>
            <div key={key}>{label} · {format(row[key])}</div>)}</>}>
            <div className="ov-point" tabIndex={0} style={{left:x(i)/5.6+'%', width:90/trend.length+'%'}}>
              {series.map(({key,color}) => <i key={key} style={{top:y(row[key])/1.6+'%',borderColor:color}}/>)}
              {(trend.length <= 7 || i%5 === 0 || i === trend.length-1) && <span>{row.day.slice(5)}</span>}
            </div>
          </Tooltip>)}
          {data && !trend.some(row => row.chats || row.tickets) && <div className="ov-empty">{t('暂无数据')}</div>}
        </div>
      </section>
      <section className="ov-box ov-status">
        <h2><PieChartFilled />{t('会话状态')}</h2>
        <div className="ov-breakdown">
          <div className="ov-donut" style={{background: total ? 'conic-gradient('+segments.join(',')+')' : 'var(--sk-line)'}}>
            <div><strong>{data ? format(total) : '—'}</strong>{t('全部会话')}</div>
          </div>
          <div className="ov-state-list">{states.map((row,i) => <div key={row.key}>
            <i style={{background:colors[i]}}/>{row.label}<b>{format(row.value)}</b>
          </div>)}</div>
        </div>
      </section>
      {canReadAgents && <section className="ov-box ov-agents">
        <h2><RobotFilled />{t('overview.agents.title')}</h2>
        {!agentRows.length && <div className="ov-empty"><RobotFilled />{agents.error ? t('加载失败') : t('暂无数据')}</div>}
        {agentRows.map(agent => <div className="ov-person" key={agent.agent_id}>
          <span>{agent.name?.slice(0,1)}</span>
          <div><b>{agent.name}</b><small>{t('自动服务')} {agent.bot} · {t('人工服务')} {agent.human}</small></div>
          {visible('conversations') && <a href={'#/conversations/'+agent.agent_id} aria-label={t('查看会话')}><ArrowRightOutlined /></a>}
        </div>)}
      </section>}
      <section className="ov-box ov-todo">
        <h2><CheckCircleFilled />{t('overview.todo.title')}<sup>{data ? pending : '—'}</sup></h2>
        {!pending && <div className="ov-empty"><CheckCircleFilled />{summary.error ? t('加载失败') : t('暂无数据')}</div>}
        {todos.map(todo => <a key={todo.page} href={'#/'+todo.path}>
          <ClockCircleOutlined />{todo.title}<b>{todo.count}</b><ArrowRightOutlined />
        </a>)}
      </section>
      <section className="ov-box ov-links">
        <h2><AppstoreFilled />{t('overview.shortcuts.title')}</h2>
        <div>{shortcuts.map(item => <a key={item.key} href={'#/'+item.key}>
          {item.icon}{item.label}</a>)}</div>
      </section>
      <section className="ov-box ov-assistant">
        <h2><MessageOutlined />{t('overview.assistant.title')}</h2>
        <div className="ov-prompts">
          <img src="/assets/skills/skill-guide-robot.png" alt="" />
          <div>{['item1','item2','item3'].map(key => {
            const prompt = t('overview.assistant.'+key);
            return <button key={key} onClick={() => onAskAssistant(prompt)}>{prompt}<ArrowRightOutlined /></button>;
          })}</div>
        </div>
          <form className="ov-assistant-form" onSubmit={event => { event.preventDefault(); if (draft.trim()) { onAskAssistant(draft); setDraft(''); } }}>
            <Input variant="borderless" value={draft} onChange={event => setDraft(event.target.value)} placeholder={t('overview.assistant.placeholder')} />
            <Button type="primary" shape="circle" htmlType="submit" icon={<SendOutlined />} aria-label={t('overview.assistant.send')} />
          </form>
        </section>

    </div>
  </div>;
}
