import { useState } from 'react';
import { AppstoreOutlined, BarChartOutlined, BookOutlined, CodeOutlined, CustomerServiceOutlined, PlusOutlined, ProfileOutlined, SearchOutlined, TeamOutlined, UnorderedListOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Empty, Input, Segmented, Select, Spin } from 'antd';
import { employeeTeamCreatePath } from '../../app/hashRouter';
import { t } from '../../i18n/index';
import { post, put } from '../../shared/api/client';
import { Alert, useAccess, useAction, useResource } from '../../shared/components/ui';
import { EmployeeTeamCreate } from './EmployeeTeamCreate';
import { EmployeeTeamDetail } from './EmployeeTeamDetail';
import type { TeamDetail, TeamDraft, TeamOptions, TeamSummary } from './employeeTeamTypes';
import './employee-teams.css';

const robot = '/assets/skills/skill-guide-robot.png';
const icons = [CustomerServiceOutlined, AppstoreOutlined, BarChartOutlined, CodeOutlined, BarChartOutlined, BookOutlined, TeamOutlined, ProfileOutlined];

export function EmployeeTeamsPage({ route, onNavigate }: { route: string; onNavigate: (path: string) => void }) {
  const { admin } = useAccess();
  const action = useAction();
  const [mine, setMine] = useState(false);
  const [app, setApp] = useState<number>();
  const [query, setQuery] = useState('');
  const [view, setView] = useState('cards');
  const apps = [t('aiTeams.customerService'), t('AI 财务运营'), t('AI 销售'), t('AI 研发'), t('aiTeams.general')];
  const creating = route === employeeTeamCreatePath;
  const activeId = creating ? undefined : route.split('/')[2];
  const editing = admin && !!activeId && route.endsWith('/edit');
  const list = useResource<TeamSummary[]>(!activeId && !creating ? '/ai-teams' : null);
  const detail = useResource<TeamDetail>(activeId ? '/ai-teams/' + activeId : null);
  const options = useResource<TeamOptions>(admin && (creating || editing) ? '/ai-teams/options' : null);
  const openTeam = (id: string) => onNavigate('/employee-teams/' + id);
  const back = () => onNavigate('/employee-teams');

  function saveTeam(draft: TeamDraft, initial?: TeamDetail) {
    void action.run(async () => {
      const saved = initial
        ? await put<TeamDetail>('/ai-teams/' + initial.id, { ...draft, revision: initial.revision })
        : await post<TeamDetail>('/ai-teams', draft);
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
    return <EmployeeTeamDetail key={activeId} team={detail.data} apps={apps} onBack={back}
      onEdit={admin ? () => { action.clear(); onNavigate('/employee-teams/' + activeId + '/edit'); } : undefined}/>;
  }
  const teams = list.data ?? [];
  const filtered = teams.filter(team => (!mine || team.mine)
    && (app === undefined || team.settings.app_ids.includes(app))
    && [team.name, team.owner_name ?? ''].some(value => value.toLowerCase().includes(query.trim().toLowerCase())));

  return <section className="employee-teams">
    <header className="et-hero">
      <div><h1>{t('团队管理')}</h1><p>{t('aiTeams.intro')}</p></div>
      <div className="et-art" aria-hidden="true"><i/><i/><i/><i/><img src={robot} alt=""/></div>
    </header>
    <div className="et-toolbar">
      <Button type={mine ? 'default' : 'primary'} onClick={() => setMine(false)}>{t('aiTeams.all')} <b>{teams.length}</b></Button>
      <Button type={mine ? 'primary' : 'default'} onClick={() => setMine(true)}>{t('aiTeams.mine')} <b>{teams.filter(team => team.mine).length}</b></Button>
      <Select aria-label={t('aiTeams.business')} placeholder={t('aiTeams.business')} allowClear value={app}
        onChange={setApp} options={apps.map((label, value) => ({ label, value }))}/>
      <Input prefix={<SearchOutlined />} allowClear value={query} onChange={event => setQuery(event.target.value)}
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
      {!list.error && !filtered.length ? <Empty description={t('aiTeams.empty')}/> :
        <div className={view === 'list' ? 'et-grid et-list' : 'et-grid'}>
          {filtered.map(team => {
            const Icon = icons[team.settings.icon] ?? TeamOutlined;
            return <article key={team.id} className="et-team" onClick={() => openTeam(team.id)}>
              <div className="et-team-top"><span className="et-icon"><Icon /></span><div>
                <h2><button className="et-open" onClick={event => { event.stopPropagation(); openTeam(team.id); }}>{team.name}</button></h2>
                <span className="et-app">{team.settings.app_ids.map(id => apps[id]).join(' · ') || apps[4]}</span>
              </div></div>
              <p>{team.description}</p>
              <div className="et-team-stats">
                <span><TeamOutlined /> {t('aiTeams.memberCount {{v0}}', { v0: team.member_count })}</span>
                <span><UserOutlined /> {team.owner_name || '—'}</span>
              </div>
            </article>;
          })}
        </div>}
    </Spin>
  </section>;
}
