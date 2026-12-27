import { useState } from 'react';
import { AppstoreOutlined, BarChartOutlined, BookOutlined, CodeOutlined, CustomerServiceOutlined, PlusOutlined, ProfileOutlined, SearchOutlined, TeamOutlined, UnorderedListOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Empty, Input, Pagination, Segmented, Select, Spin } from 'antd';
import { employeeTeamCreatePath } from '../../app/hashRouter';
import { t } from '../../i18n/index';
import { post, put } from '../../shared/api/client';
import { Alert, useAccess, useAction, useResource } from '../../shared/components/ui';
import { AvatarImage } from '../../shared/components/AvatarImage';
import { EmployeeTeamCreate } from './EmployeeTeamCreate';
import { EmployeeTeamDetail } from './EmployeeTeamDetail';
import type { TeamDetail, TeamDraft, TeamOptions, TeamSummary } from './employeeTeamTypes';
import { readinessText } from './TeamTaskCenter';
import './employee-teams.css';

const robot = '/assets/skills/skill-guide-robot.png';
const icons = [CustomerServiceOutlined, AppstoreOutlined, BarChartOutlined, CodeOutlined, BarChartOutlined, BookOutlined, TeamOutlined, ProfileOutlined];

export function EmployeeTeamsPage({ route, onNavigate }: { route: string; onNavigate: (path: string) => void }) {
  const { admin, operator } = useAccess();
  const action = useAction();
  const [eligible, setEligible] = useState<boolean>();
  const [mine, setMine] = useState(false);
  const [app, setApp] = useState<number>();
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(12);
  const [view, setView] = useState('cards');
  const apps = [t('aiTeams.customerService'), t('AI 财务运营'), t('AI 销售'), t('AI 研发'), t('aiTeams.general')];
  const creating = route === employeeTeamCreatePath;
  const activeId = creating ? undefined : route.split('/')[2];
  const editing = admin && !!activeId && route.endsWith('/edit');
  const list = useResource<TeamSummary[]>(!activeId && !creating ? '/ai-teams' : null, 30000);
  const detail = useResource<TeamDetail>(activeId ? '/ai-teams/' + activeId : null);
  const options = useResource<TeamOptions>(admin && (creating || editing) ? '/ai-teams/options' : null);
  const openTeam = (id: string) => onNavigate('/employee-teams/' + id);
  const back = () => onNavigate('/employee-teams');

  function saveTeam(draft: TeamDraft, initial?: TeamDetail) {
    void action.run(async () => {
      const saved = await (initial
        ? put<TeamDetail>('/ai-teams/' + initial.id, { ...draft, revision: initial.revision })
        : post<TeamDetail>('/ai-teams', draft)).catch((error: unknown) => {
          if (error instanceof Error && error.message.includes('ai_team_codex_cli_required')) {
            throw new Error(t('aiTeams.cliHint'));
          }
          throw error;
        });
      setEligible(undefined);
      setMine(false);
      setApp(undefined);
      setQuery('');
      list.refresh();
      detail.refresh();
      openTeam(saved.id);
    });
  }

  if (creating || editing) {
    if (!admin) return <Button onClick={back}>{t('返回列表')}</Button>;
    const initial = detail.data && detail.data.id === activeId ? detail.data : undefined;
    const loadError = options.error || (editing ? detail.error : '');
    if (loadError) return <><Alert error={loadError}/><Button onClick={back}>{t('返回列表')}</Button></>;
    if (!options.data || (editing && !initial)) return <Spin />;
    return <EmployeeTeamCreate key={initial?.id ?? 'new'} apps={apps} initial={initial}
      options={options.data} busy={action.busy} error={action.error}
      onCancel={() => { action.clear(); if (activeId) openTeam(activeId); else back(); }}
      onCreate={draft => saveTeam(draft, initial)} />;
  }
  if (activeId) {
    if (detail.error) return <><Alert error={detail.error}/><Button onClick={back}>{t('返回列表')}</Button></>;
    if (!detail.data || detail.data.id !== activeId) return <Spin />;
    return <EmployeeTeamDetail key={activeId} team={detail.data} startTasks={route.endsWith('/tasks')} apps={apps} onBack={back}
      onAvatarChanged={list.refresh}
      onEdit={admin ? () => { action.clear(); onNavigate('/employee-teams/' + activeId + '/edit'); } : undefined}/>;
  }
  const teams = list.data ?? [];
  const readyForWork = (team: typeof teams[number]) => team.executor_eligible ||
    (team.settings.realtime && team.engine_label === 'ReAct' && team.executor_block_reason === 'ai_team_codex_cli_required');
  const ready = teams.filter(readyForWork).length;
  const filtered = teams.filter(team => (eligible === undefined || eligible === !!readyForWork(team)) && (!mine || team.mine)
    && (app === undefined || team.settings.app_ids.includes(app))
    && [team.name, team.owner_name ?? ''].some(value => value.toLowerCase().includes(query.trim().toLowerCase())));

  const current = Math.min(page, Math.max(1, Math.ceil(filtered.length / pageSize)));
  const visibleTeams = filtered.slice((current - 1) * pageSize, current * pageSize);

  return <section className="employee-teams">
    <header className="et-hero">
      <div><h1>{t('团队管理')}</h1><p>{t('aiTeams.intro')}</p></div>
      <div className="et-art" aria-hidden="true"><i/><i/><i/><i/><img src={robot} alt=""/></div>
    </header>
    {!!teams.length && <div className="et-counts">
      {([['all', teams.length, undefined], ['ready', ready, true], ['blocked', teams.length - ready, false]] as const).map(([key, count, value]) =>
        <button type="button" key={key} aria-pressed={eligible === value} onClick={() => { setEligible(value); setMine(false); setPage(1); }}>
          {t('aiTeams.' + key)}<strong>{count}</strong>
        </button>)}
      <div>{t('aiTeams.seats')}<strong>{teams.reduce((total, team) => total + team.member_count, 0)}</strong></div>
    </div>}
    <div className="et-toolbar">
      <Button type={mine || eligible !== undefined ? 'default' : 'primary'} onClick={() => { setMine(false); setEligible(undefined); setPage(1); }}>{t('aiTeams.all')} <b>{teams.length}</b></Button>
      <Button type={mine ? 'primary' : 'default'} onClick={() => { setMine(true); setEligible(undefined); setPage(1); }}>{t('aiTeams.mine')} <b>{teams.filter(team => team.mine).length}</b></Button>
      <Select aria-label={t('aiTeams.business')} placeholder={t('aiTeams.business')} allowClear value={app}
        onChange={value => { setApp(value); setPage(1); }} options={apps.map((label, value) => ({ label, value }))}/>
      <Input prefix={<SearchOutlined />} allowClear value={query} onChange={event => { setQuery(event.target.value); setPage(1); }}
        placeholder={t('aiTeams.search')} aria-label={t('aiTeams.search')}/>
      <Segmented value={view} onChange={setView} aria-label={t('aiTeams.layout')} options={[
        { value: 'cards', icon: <AppstoreOutlined aria-label={t('卡片视图')}/> },
        { value: 'list', icon: <UnorderedListOutlined aria-label={t('列表')}/> },
      ]}/>
      {admin && <Button type="primary" icon={<PlusOutlined />} onClick={() => { action.clear(); onNavigate(employeeTeamCreatePath); }}>
        {t('aiTeams.create')}
      </Button>}
    </div>
    <Alert error={list.error}/>
    <Spin spinning={list.loading}>
      {!list.error && !filtered.length ? <Empty description={teams.length ? t('aiTeams.empty') : t('aiTeams.setup')}>
        {!!teams.length && <Button onClick={() => { setQuery(''); setMine(false); setApp(undefined); setEligible(undefined); setPage(1); }}>{t('aiTeams.reset')}</Button>}
      </Empty> :
        <div className={view === 'list' ? 'et-grid et-list' : 'et-grid'}>
          {visibleTeams.map(team => {
            const Icon = icons[team.settings.icon] ?? TeamOutlined;
            return <article key={team.id} className="et-team" onClick={() => openTeam(team.id)}>
              <div className="et-team-top"><span className="et-icon"><AvatarImage url={team.avatar_url} fallback={<Icon />} /></span><div>
                <h2><button className="et-open" onClick={event => { event.stopPropagation(); openTeam(team.id); }}>{team.name}</button></h2>
                <span className="et-app">{team.settings.app_ids.map(id => apps[id]).join(' · ') || apps[4]}</span>
              </div></div>
              <p>{team.description}</p>
              <div className="et-team-stats">
                <span><TeamOutlined /> {t('aiTeams.memberCount {{v0}}', { v0: team.member_count })}</span>
                <span><UserOutlined /> {team.owner_name || '—'}</span>
              </div>
              <div className="et-team-bottom">
                <div><strong>{team.executor_name || '—'}</strong> · {team.engine_label || '—'}
                  <small data-ready={!!readyForWork(team)}>{team.settings.realtime && readyForWork(team) ? t('实时客服团队') : team.executor_eligible ? t('aiTeams.ready') : readinessText(team.executor_block_reason)}</small>
                </div>
                {team.settings.realtime ? <Button type="link" onClick={event => {
                  event.stopPropagation(); onNavigate('/employee-teams/' + team.id);
                }}>{t('查看详情')}</Button> : (team.executor_eligible ? operator : admin) && <Button size="small" type="link" onClick={event => {
                  event.stopPropagation();
                  onNavigate('/employee-teams/' + team.id + (team.executor_eligible ? '/tasks' : '/edit'));
                }}>{t(team.executor_eligible ? 'aiTeams.dispatch' : 'aiTeams.repair')}</Button>}
              </div>
            </article>;
          })}
        </div>}
      {filtered.length > 0 && <div className="et-pagination">
        <span>{t('共 {{count}} 条', { count: filtered.length })}</span>
        {filtered.length > 12 && <Pagination
          current={current}
          total={filtered.length}
          pageSize={pageSize}
          pageSizeOptions={[12, 24, 48]}
          showSizeChanger
          responsive
          onChange={(next, size) => {
            setPage(size === pageSize ? next : 1);
            setPageSize(size);
          }}
        />}
      </div>}
    </Spin>
  </section>;
}
