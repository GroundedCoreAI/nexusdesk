import { useState } from 'react';
import { AppstoreOutlined, ArrowLeftOutlined, BarChartOutlined, CalendarOutlined, CheckCircleFilled, ClockCircleFilled, CustomerServiceOutlined, DownOutlined, EditOutlined, HeartFilled, PlusOutlined, ProfileOutlined, SafetyCertificateOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Dropdown, Input, Modal, Select, Tabs } from 'antd';
import type { Team } from './EmployeeTeamsPage';
import { EmployeeTeamCollaboration } from './EmployeeTeamCollaboration';
import { analysisRanges, EmployeeTeamAnalytics } from './EmployeeTeamAnalytics';
import './employee-team-detail.css';

const robot = '/assets/skills/skill-guide-robot.png';
const serviceMembers = [
  ['AI 客服主管', '团队主管', '任务分配、复杂问题协调、质量把控', '运行中', '1,256'],
  ['智能客服专员', '客服专员', '客户咨询解答、订单查询、信息引导', '运行中', '8,942'],
  ['售后服务专员', '售后专员', '退换货处理、售后进度跟踪', '运行中', '2,673'],
  ['投诉处理专员', '投诉专员', '客户投诉受理、原因分析与解决', '孵化', '1,108'],
  ['服务质检专员', '质检专员', '会话质量评估、服务优化建议', '已停用', '0'],
];
const metrics = [
  { label: '任务执行量', value: '12.8 万', change: '↑ 12.5%', icon: ProfileOutlined, color: '#1677ff' },
  { label: '任务成功率', value: '98.6%', change: '↑ 0.8%', icon: CheckCircleFilled, color: '#0cbb97' },
  { label: '平均执行时长', value: '2.8s', change: '↓ 18.4%', icon: ClockCircleFilled, color: '#8d53fa' },
  { label: '客户满意度', value: '96.5%', change: '↑ 1.2%', icon: HeartFilled, color: '#ec881f' },
];

export function EmployeeTeamDetail({ team, app, onBack, onSave }: { team: Team; app: string; onBack: () => void; onSave: (team: Team) => void }) {
  const service = team.id === 0;
  const [tab,setTab] = useState('overview');
  const [analysisRange,setAnalysisRange] = useState('7');
  const members = team.memberRows ?? (service ? serviceMembers : Array.from({ length: team.members }, (_, index) =>
    [index === 0 ? 'AI 团队主管' : `AI 员工 ${index + 1}`, index === 0 ? '团队主管' : '执行专员', team.description, team.status, '—']));
  const [editing, setEditing] = useState<'team' | 'member' | 'scope'>();
  const [name, setName] = useState('');
  const [description, setDescription] = useState(team.description);
  const scope = team.scope ?? (service ? '客户咨询、订单查询、售后处理、投诉受理、主动关怀' : team.description);
  const [period, setPeriod] = useState('7');
  const saveMembers = (memberRows: string[][]) => onSave({ ...team, memberRows, members: memberRows.length, executor: memberRows.some(([name]) => name === team.executor) ? team.executor : undefined });
  const startEdit = (kind: 'team' | 'member' | 'scope') => {
    setName(kind === 'team' ? team.name : '');
    setDescription(kind === 'scope' ? scope : team.description);
    setEditing(kind);
  };

  const memberPanel = <article className="etd-panel">
    <div className="etd-heading"><h2>团队成员（{members.length}）</h2><Button type="link" icon={<PlusOutlined/>} onClick={() => startEdit('member')}>添加成员</Button></div>
    <div className="etd-table-wrap"><table><thead><tr>{['员工名称','岗位/角色','主要职责','运行状态','今日任务','操作'].map(label => <th key={label}>{label}</th>)}</tr></thead>
    <tbody>{members.map(([member, role, duties, status, tasks], index) => <tr key={index}><td><img src={robot} alt=""/>{member}</td><td><span className="etd-role">{role}</span></td><td>{duties}</td><td><span className="et-status" data-status={status}>{status}</span></td><td>{tasks}</td><td><Dropdown trigger={['click']} menu={{items:[{key:'remove',label:'移出团队',danger:true}],onClick:() => { saveMembers(members.filter((_, i) => i !== index)); }}}><Button size="small" type="text" aria-label={member + '操作'}>⋯</Button></Dropdown></td></tr>)}</tbody></table></div>
  </article>;

  const trend = <article className="etd-panel">
    <div className="etd-heading"><h2>任务执行趋势</h2><Select aria-label="趋势时间范围" value={period} onChange={setPeriod} options={[{value:'7',label:'近 7 天'},{value:'30',label:'近 30 天'}]}/></div>
    <div className="etd-legend"><span>● 执行任务数</span><span>● 成功任务数</span></div>
    <div className="etd-chart" role="img" aria-label="执行任务数和成功任务数随时间变化">
      <div className="etd-axis"><span>20k</span><span>15k</span><span>10k</span><span>5k</span><span>0</span></div>
      <div className="etd-plot">
        <div className="etd-curve etd-curve-blue" data-period={period}/><div className="etd-curve etd-curve-purple" data-period={period}/>
        <div className="etd-dates">{(period === '7' ? ['08-07','08-08','08-09','08-10','08-11','08-12','08-13'] : ['07-15','07-20','07-25','07-30','08-04','08-09','08-13']).map(date => <span key={date}>{date}</span>)}</div>
      </div>
    </div>
  </article>;

  const overview = <div className="etd-grid">
    <article className="etd-panel"><h2>核心指标 <small>（近 7 天）</small></h2><div className="etd-metrics">
      {metrics.map(({label,value,change,icon:Icon,color},index) => <div key={label} style={{borderColor:color+'24'}}><div className="etd-metric-head"><span style={{color,background:color+'15'}}><Icon/></span><div>{label}<strong>{service ? value : index === 0 ? team.tasks : '—'}</strong></div></div>{service && <small>{change}</small>}<div className="et-trend" style={{color}} aria-hidden="true"/></div>)}
    </div></article>
    <article className="etd-panel"><div className="etd-heading"><h2>团队职责与业务范围</h2><Button type="link" icon={<EditOutlined/>} onClick={() => startEdit('scope')}>编辑</Button></div>
      <dl className="etd-scope"><dt>团队目标</dt><dd>{service ? '提升客户服务效率与满意度，降低人工处理成本' : team.description}</dd><dt>服务范围</dt><dd>{scope}</dd><dt>服务渠道</dt><dd>{team.channels ? team.channels.join('、') || '待配置' : service ? 'Web、APP、微信、企业微信、电话' : 'NexusDesk 工作台'}</dd><dt>SLA</dt><dd>{team.sla ?? (service ? '普通咨询 ≤ 30s ｜ 复杂问题 ≤ 5min ｜ 投诉处理 ≤ 4h' : '待配置')}</dd></dl>
    </article>
    {memberPanel}{trend}
  </div>;

  return <section className="employee-teams etd">
    <div className="etd-heading etd-breadcrumb"><div><Button type="text" icon={<ArrowLeftOutlined/>} aria-label="返回员工团队" onClick={onBack}/> AI 员工 / <Button type="link" onClick={onBack}>员工团队</Button> / 团队详情</div><div>{tab === 'analytics' && <Select className="eta-range" prefix={<CalendarOutlined/>} aria-label="运行分析时间范围" value={analysisRange} options={analysisRanges} onChange={setAnalysisRange}/>} <Button icon={<EditOutlined/>} onClick={() => startEdit('team')}>编辑团队</Button> <Dropdown trigger={['click']} menu={{items:[{key:'back',label:'返回员工团队'}],onClick:onBack}}><Button>更多 <DownOutlined/></Button></Dropdown></div></div>
    <header className="et-hero etd-hero">
      <div className="etd-identity"><span className="et-icon">{service ? <CustomerServiceOutlined/> : <TeamOutlined/>}</span><div><h1>{team.name} <span className="et-status" data-status={team.status}>{team.status}</span></h1><p>{app}应用 · {team.description}</p><div className="etd-tags">{(service ? ['客服服务','售后支持','投诉处理','客户关怀'] : team.duties?.length ? team.duties : [app]).map(tag => <b key={tag}>{tag}</b>)}</div></div></div>
      {tab === 'collaboration' ? <div className="etd-collab-summary">{[
        {label:'团队成员',value:members.length,icon:TeamOutlined},{label:'今日任务',value:service ? '1,256' : '—',icon:ProfileOutlined},
        {label:'成功率',value:service ? '98.6%' : '—',icon:CheckCircleFilled},{label:'平均耗时',value:service ? '2.8s' : '—',icon:ClockCircleFilled},
      ].map(({label,value,icon:Icon}) => <div key={label}><Icon/><span>{label}<strong>{value}</strong></span></div>)}</div> : <div className="et-art" aria-hidden="true"><i/><i/><img src={robot} alt=""/></div>}
      {tab !== 'collaboration' && <dl className="etd-meta"><dt><UserOutlined/> 团队负责人</dt><dd>{team.owner}</dd><dt><ClockCircleFilled/> 创建时间</dt><dd>2025-06-10</dd><dt><AppstoreOutlined/> 所属应用</dt><dd>{app}</dd></dl>}
    </header>
    <Tabs className="etd-tabs" activeKey={tab} onChange={setTab} items={[
      {key:'overview',label:'团队概览',icon:<CustomerServiceOutlined/>,children:overview},
      {key:'members',label:'团队成员',icon:<TeamOutlined/>,children:memberPanel},
      {key:'collaboration',label:'协作配置',icon:<AppstoreOutlined/>,children:<EmployeeTeamCollaboration
        members={members.map(([name]) => name)} service={service} config={team.collaborationConfig} mode={team.collaboration} executor={team.executor}
        onChange={collaborationConfig => onSave({...team,collaborationConfig})} onMode={collaboration => onSave({...team,collaboration})} onExecutor={executor => onSave({...team,executor})}/>},
      {key:'permissions',label:'资源与权限',icon:<SafetyCertificateOutlined/>,children:<article className="etd-panel"><h2>资源与权限</h2><p>所属应用 {app}</p><p>访问范围 · 团队成员</p>{team.ownerPermissions && <p>负责人权限 · {team.ownerPermissions.join('、') || '未授予'}</p>}{team.dataAccess && <p>业务数据权限 · {team.dataAccess}</p>}</article>},
      {key:'tasks',label:'执行任务',icon:<ProfileOutlined/>,children:<article className="etd-panel"><h2>执行任务</h2><p>每周执行量 {team.tasks}</p></article>},
      {key:'analytics',label:'运行分析',icon:<BarChartOutlined/>,children:<EmployeeTeamAnalytics range={analysisRange} service={service} members={members.map(([name])=>name)}/>},
    ]}/>
    <Modal open={Boolean(editing)} title={editing === 'member' ? '添加成员' : editing === 'scope' ? '编辑服务范围' : '编辑团队'} okText="保存" cancelText="取消" onCancel={() => setEditing(undefined)}
      okButtonProps={{disabled: editing === 'scope' ? !description.trim() : !name.trim()}} onOk={() => {
        if (editing === 'team') onSave({...team,name:name.trim(),description:description.trim()});
        if (editing === 'scope') onSave({ ...team, scope: description.trim() });
        if (editing === 'member') saveMembers([...members, [name.trim(), '执行专员', '待分配', '调试中', '0']]);
        setEditing(undefined);
      }}>
      {editing !== 'scope' && <Input aria-label="名称" placeholder="请输入名称" value={name} onChange={event => setName(event.target.value)}/>}
      {editing !== 'member' && <Input.TextArea aria-label={editing === 'scope' ? '服务范围' : '团队简介'} value={description} onChange={event => setDescription(event.target.value)} rows={3} style={{marginTop:12}}/>}
    </Modal>
  </section>;
}
