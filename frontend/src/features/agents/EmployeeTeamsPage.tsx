import { useState } from 'react';
import { AppstoreOutlined, BarChartOutlined, BookOutlined, CheckCircleFilled, CodeOutlined, CustomerServiceOutlined, EllipsisOutlined, PlusOutlined, ProfileOutlined, RobotOutlined, SafetyCertificateOutlined, SearchOutlined, TeamOutlined, UnorderedListOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Dropdown, Empty, Input, Segmented, Select } from 'antd';
import { employeeTeamCreatePath } from '../../app/hashRouter';
import { EmployeeTeamCreate } from './EmployeeTeamCreate';
import { EmployeeTeamDetail } from './EmployeeTeamDetail';
import type { CollaborationConfig } from './EmployeeTeamCollaboration';
import './employee-teams.css';

const robot = '/assets/skills/skill-guide-robot.png';
const apps = ['AI 客服', 'AI 财务', 'AI 销售', 'AI 研发', '通用'];
const icons = [CustomerServiceOutlined, AppstoreOutlined, BarChartOutlined, CodeOutlined, BarChartOutlined, BookOutlined, SafetyCertificateOutlined, ProfileOutlined];
const metrics = [
  { label: '团队总数', value: '12', growth: '20.0%', icon: TeamOutlined, color: '#1677ff' },
  { label: 'AI 员工总数', value: '48', growth: '14.3%', icon: RobotOutlined, color: '#16bba6' },
  { label: '本月执行任务', value: '12.8 万', growth: '18.6%', icon: ProfileOutlined, color: '#8656ff' },
  { label: '任务成功率', value: '98.2%', growth: '0.6%', icon: CheckCircleFilled, color: '#06bc91' },
];
const seed = [
  ['智能客服团队', 0, '处理客户咨询、订单查询、售后服务与投诉', 5, '2.8 万', '运行中'],
  ['财务运营团队', 1, '负责报销审核、对账处理、财务分析与合规风控', 6, '1.9 万', '运行中'],
  ['销售增长团队', 2, '客户线索处理、商机跟进、销售分析与业务预测', 4, '1.6 万', '运行中'],
  ['研发协作团队', 3, '研发需求分析、代码生成、测试验证与文档管理', 6, '1.2 万', '运行中'],
  ['数据分析团队', 4, '企业经营数据分析、报表生成与决策洞察', 4, '8,620', '运行中'],
  ['知识运营团队', 4, '知识库建设、内容治理与知识问答优化', 3, '6,780', '运行中'],
  ['合规风控团队', 4, '业务合规审核、风险识别与异常预警', 3, '3,260', '调试中'],
  ['企业助手团队', 4, '提供企业通用的办公协助、信息查询与流程支持', 2, '1,480', '已停用'],
  ['客户体验团队', 0, '整理客户反馈并追踪服务质量', 4, '1,320', '运行中'],
  ['经营计划团队', 1, '跟踪预算、收支和月度经营目标', 4, '920', '运行中'],
  ['市场洞察团队', 2, '汇总市场动态和行业数据', 4, '820', '调试中'],
  ['研发效能团队', 3, '跟踪研发交付与测试质量', 3, '760', '运行中'],
] as const;

export type Team = { id: number; name: string; app: number; description: string; members: number; tasks: string; status: string; owner: string; mine: boolean; memberRows?: string[][]; scope?: string; identifier?: string; type?: string; duties?: string[]; appIds?: number[]; icon?: number; channels?: string[]; sla?: string; dataAccess?: string; executor?: string; collaboration?: string; ownerKind?: string; ownerPermissions?: string[]; collaborationConfig?: CollaborationConfig };

export function EmployeeTeamsPage({ route, onNavigate }: { route: string; onNavigate: (path: string) => void }) {
  const [teams, setTeams] = useState<Team[]>(() => seed.map(([name, app, description, members, tasks, status], id) => ({
    id, name, app, description, members, tasks, status, owner: id % 4 === 0 ? '张晓雯' : '李明', mine: id % 4 === 0,
  })));
  const [mine, setMine] = useState(false);
  const [app, setApp] = useState<number>();
  const [query, setQuery] = useState('');
  const [view, setView] = useState('cards');
  const activeId = route.split('/')[2];
  const active = teams.find(team => String(team.id) === activeId);
  const openTeam = (id: number) => onNavigate('/employee-teams/' + id);
  if (route === employeeTeamCreatePath) return <EmployeeTeamCreate apps={apps} onCancel={() => onNavigate('/employee-teams')} onCreate={draft => {
    const id = Math.max(...teams.map(team => team.id)) + 1;
    setTeams(current => [{ ...draft, id }, ...current]);
    setMine(false);
    setApp(undefined);
    setQuery('');
    openTeam(id);
  }}/>;
  if (active) return <EmployeeTeamDetail key={active.id} team={active} app={active.appIds?.length ? active.appIds.map(id => apps[id]).join('、') : apps[active.app]} onBack={() => onNavigate('/employee-teams')} onSave={updated => setTeams(current => current.map(team => team.id === updated.id ? updated : team))}/>;
  if (activeId) return <Empty description="团队不存在"><Button onClick={() => onNavigate('/employee-teams')}>返回员工团队</Button></Empty>;
  const filtered = teams.filter(team => (!mine || team.mine) && (app === undefined || (team.appIds?.length ? team.appIds : [team.app]).includes(app))
    && [team.name, team.owner].some(value => value.toLowerCase().includes(query.trim().toLowerCase())));

  return <section className="employee-teams">
    <header className="et-hero">
      <div><span>AI 员工 · 员工团队</span><h1>员工团队</h1><p>以团队方式组织和管理 AI 员工，明确分工、协同执行，驱动业务高效运营</p></div>
      <div className="et-art" aria-hidden="true"><i/><i/><i/><i/><img src={robot} alt="" /></div>
    </header>
    <div className="et-metrics">{metrics.map(({ label, value, growth, icon: Icon, color }, index) => <article key={label}>
      <span className="et-icon" style={{ color }}><Icon /></span>
      <div>{label}<strong>{index === 0 ? teams.length : value}</strong><small>↑ {growth}</small></div>
      <div className="et-trend" style={{ color }} aria-hidden="true"/>
    </article>)}</div>
    <div className="et-toolbar">
      <Button type={mine ? 'default' : 'primary'} onClick={() => setMine(false)}>全部团队 <b>{teams.length}</b></Button>
      <Button type={mine ? 'primary' : 'default'} onClick={() => setMine(true)}>我负责的 <b>{teams.filter(team => team.mine).length}</b></Button>
      <Select aria-label="按业务应用筛选" placeholder="按业务应用" allowClear value={app} onChange={setApp} options={apps.map((label, value) => ({ label, value }))}/>
      <Input prefix={<SearchOutlined />} allowClear value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索团队名称、负责人…" aria-label="搜索团队"/>
      <Segmented value={view} onChange={setView} aria-label="团队展示方式" options={[{ value: 'cards', icon: <AppstoreOutlined aria-label="卡片视图"/> }, { value: 'list', icon: <UnorderedListOutlined aria-label="列表视图"/> }]}/>
      <Button type="primary" icon={<PlusOutlined />} href={`#${employeeTeamCreatePath}`} onClick={event => { event.preventDefault(); onNavigate(employeeTeamCreatePath); }}>创建团队</Button>
    </div>
    {filtered.length === 0 ? <Empty description="没有符合条件的团队"/> : <div className={view === 'list' ? 'et-grid et-list' : 'et-grid'}>
      {filtered.map(team => {
        const Icon = icons[team.icon ?? team.id % icons.length];
        return <article key={team.id} className="et-team" onClick={() => openTeam(team.id)}>
          <div className="et-team-top"><span className="et-icon"><Icon /></span><div><h2><button className="et-open" onClick={event => { event.stopPropagation(); openTeam(team.id); }}>{team.name}</button></h2><span className="et-app">{apps[team.app]}</span></div><span className="et-status" data-status={team.status}>{team.status}</span></div>
          <p>{team.description}</p>
          <div className="et-team-stats"><span><UserOutlined /> {team.members} 名员工</span><span><ProfileOutlined /> {team.tasks}/周</span></div>
          <div className="et-team-bottom"><div className="et-avatars" aria-hidden="true">{Array.from({ length: Math.min(team.members, 3) }, (_, i) => <img key={i} src={robot} alt="" />)}{team.members > 3 && <span>+{team.members - 3}</span>}</div>
            <Dropdown trigger={['click']} menu={{ items: [{ key: 'details', label: '查看团队' }], onClick: ({ domEvent }) => { domEvent.stopPropagation(); openTeam(team.id); } }}><Button type="text" onClick={event => event.stopPropagation()} icon={<EllipsisOutlined rotate={90}/>} aria-label={team.name + '操作'}/></Dropdown>
          </div>
        </article>;
      })}
    </div>}
  </section>;
}
