import { useState } from 'react';
import { Alert } from '../../shared/components/ui';
import { AppstoreOutlined, CheckOutlined, ArrowLeftOutlined, ArrowRightOutlined, BarChartOutlined, BookOutlined, CodeOutlined, CustomerServiceOutlined, EditOutlined, InfoCircleOutlined, ProfileOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { Button, Checkbox, Collapse, Dropdown, Input, Radio, Select, Steps } from 'antd';
import { t } from '../../i18n/index';
import type { TeamCandidate, TeamDetail, TeamDraft, TeamOptions } from './employeeTeamTypes';
import { EmployeeTeamMembers, type MemberSelection } from './EmployeeTeamMembers';
import { EmployeeTeamOwner, type OwnerKind } from './EmployeeTeamOwner';
import './employee-team-create.css';

const stages = [
  ['基本信息', '设置团队名称、标识、描述和职责'],
  ['业务绑定', '选择团队所属的业务应用与服务范围'],
  ['选择团队成员', '从已有 AI 员工中添加成员并分配岗位'],
  ['团队负责人', '指定人工或 AI 员工担任负责人'],
];
const duties = ['客户咨询应答', '订单查询与跟踪', '售后服务处理', '投诉受理与分析', '客户关系维护', '服务质量评估'];
const icons = [CustomerServiceOutlined, AppstoreOutlined, BarChartOutlined, CodeOutlined, BarChartOutlined, BookOutlined, SafetyCertificateOutlined, ProfileOutlined];
const appDescriptions = ['客户咨询、订单查询、售后与投诉处理', '报销审核、对账处理、财务分析', '线索跟进、客户管理、销售分析', '需求分析、代码生成、测试与文档', '文档处理、知识问答、企业内助'];
const channels = ['Web 在线客服', '移动 App', '微信公众号', '企业微信', '电话客服', '邮件服务'];
const slaOptions = ['标准服务（首次响应 ≤ 30s）', '快速服务（首次响应 ≤ 10s）', '人工跟进（首次响应 ≤ 5min）'];
const iconLabels = ['客服','财务','销售','研发','分析','知识','风控','通用'];

export function EmployeeTeamCreate({ apps, options, initial, busy, error, onCancel, onCreate }: {
  apps: string[];
  options: TeamOptions;
  initial?: TeamDetail;
  busy: boolean;
  error: string;
  onCancel: () => void;
  onCreate: (team: TeamDraft) => void;
}) {
  const settings = initial?.settings;
  const [step, setStep] = useState(0);
  const [name, setName] = useState(initial?.name ?? '');
  const [identifier, setIdentifier] = useState(initial?.identifier ?? '');
  const [description, setDescription] = useState(initial?.description ?? '');
  const [type, setType] = useState(settings?.type || '业务团队');
  const [icon, setIcon] = useState(settings?.icon ?? 0);
  const [selectedDuties, setDuties] = useState<string[]>(settings?.duties ?? []);
  const [appIds, setAppIds] = useState<number[]>(settings?.app_ids ?? []);
  const [selectedChannels, setChannels] = useState(settings?.channels ?? []);
  const [scenes, setScenes] = useState(settings?.scope ? settings.scope.split('、') : []);
  const [sla, setSla] = useState(settings?.sla || slaOptions[0]);
  const isReception = (id: string) => options.agents.some(a => a.id === id && a.engine_label === 'ReAct' && a.executor_block_reason === 'ai_team_codex_cli_required');
  const candidates: TeamCandidate[] = options.agents.map(agent => ({
    id: agent.id, name: agent.name, role: agent.job_title || t('aiTeams.member'),
    responsibility: (agent.job_description ?? '').slice(0, 100),
    tag: [agent.employee_no, agent.engine_label || t('aiTeams.unknown'), !agent.executor_eligible && !isReception(agent.id) && t('aiTeams.blocked')].filter(Boolean).join(' · '),
    available: agent.executor_eligible || isReception(agent.id),
    avatar_url: agent.avatar_url,
  }));
  const [selection, setSelection] = useState<MemberSelection>({
    members: initial?.members.map(member => ({
      id: member.agent_id, name: member.name, role: member.role, responsibility: member.responsibility,
      tag: member.engine_label || t('aiTeams.unknown'), available: member.executor_eligible || isReception(member.agent_id),
      avatar_url: member.avatar_url,
    })) ?? [],
    executor: initial?.default_agent_id ?? '',
  });
  const memberIds = selection.members.map(member => member.id);
  const [ownerKind, setOwnerKind] = useState<OwnerKind>(initial?.owner_user_id ? 'human' : 'ai');
  const [aiOwner, setAiOwner] = useState(initial?.owner_agent_id ?? '');
  const [humanOwner, setHumanOwner] = useState(initial?.owner_user_id ?? '');
  const owner = ownerKind === 'ai' ? aiOwner : humanOwner;
  const Icon = icons[icon];
  const validIdentifier = !identifier.trim() || /^[a-z0-9]+(?:[-_][a-z0-9]+)*$/i.test(identifier.trim());
  const canContinue = [Boolean(name.trim() && description.trim() && validIdentifier), type === '通用团队' || appIds.length > 0, selection.members.length > 0 && selection.members.every(member => member.role.trim())
    && selection.members.some(member => member.id === selection.executor && (member.available || (initial?.default_agent_id === member.id && initial.executor_block_reason === 'ai_team_codex_cli_required'))),
    ownerKind === 'ai' ? memberIds.includes(owner) : options.owners.some(user => user.id === owner)][step];

  function advance() {
    if (!canContinue || busy) return;
    if (step < stages.length - 1) {
      if (step === 2 && !memberIds.includes(aiOwner)) setAiOwner(memberIds[0] ?? '');
      setStep(step + 1);
      return;
    }
    onCreate({
      name: name.trim(), identifier: identifier.trim() || null, description: description.trim(),
      settings: { ...(isReception(selection.executor) ? { realtime: true } : {}), type, icon, duties: selectedDuties, app_ids: appIds, scope: scenes.join('、'),
        channels: selectedChannels, sla },
      members: selection.members.map(member => ({
        agent_id: member.id, role: member.role.trim(), responsibility: member.responsibility.trim(),
      })),
      owner_agent_id: ownerKind === 'ai' ? owner : null,
      owner_user_id: ownerKind === 'human' ? owner : null,
      default_agent_id: selection.executor,
    });

  }

  return <section className="employee-teams etc">
    <header className="et-hero etc-hero"><div>
      <div><Button type="text" aria-label="返回员工团队" icon={<ArrowLeftOutlined/>} onClick={onCancel}/> AI 员工 / <Button type="link" onClick={onCancel}>员工团队</Button> / {initial ? t("aiTeams.edit") : "创建员工团队"}</div>
      <h1>{initial ? t("aiTeams.edit") : "创建员工团队"}</h1><p>通过四个步骤完成团队创建，组织 AI 员工并明确分工协作</p>
    </div></header>
    <div className="etc-layout">
      <div className="etc-main">
        <div className="etd-panel etc-steps"><Steps current={step} items={stages.map(([title]) => ({title}))}/></div>
        <form className="etd-panel etc-form" onSubmit={event => { event.preventDefault(); advance(); }}>
          <Alert error={error}/>
          <h2>{stages[step][0]} <small><b>*</b>为必填项</small></h2>
          {step === 0 && <>
            <div className="etc-basic">
              <div><strong>团队图标</strong><div className="etc-icon"><Icon/><Dropdown trigger={['click']} menu={{items:iconLabels.map((label,index) => ({key:String(index),label})), onClick:({key}) => setIcon(Number(key))}}><Button shape="circle" aria-label="选择团队图标" icon={<EditOutlined/>}/></Dropdown></div></div>
              <div className="etc-fields">
                <label><strong><b>*</b> 团队名称</strong><Input aria-label="团队名称" maxLength={50} showCount placeholder="例如：智能客服团队" value={name} onChange={event => setName(event.target.value)}/></label>
                <label><strong>团队标识 <InfoCircleOutlined title="支持字母、数字、连字符和下划线"/></strong><Input aria-label="团队标识" maxLength={50} showCount placeholder="customer-service" status={validIdentifier ? undefined : 'error'} value={identifier} onChange={event => setIdentifier(event.target.value)}/>{!validIdentifier && <small role="alert">请输入由字母或数字组成的标识，可用连字符或下划线分隔。</small>}</label>
              </div>
              <div><strong>团队类型</strong><Radio.Group className="etc-types" value={type} onChange={event => setType(event.target.value)}>
                <Radio value="业务团队"><strong>业务团队</strong><small>面向具体业务场景的 AI 团队</small></Radio>
                <Radio value="通用团队"><strong>通用团队</strong><small>跨业务、通用型的 AI 团队</small></Radio>
              </Radio.Group></div>
            </div>
            <label><strong><b>*</b> 团队描述</strong><Input.TextArea aria-label="团队描述" maxLength={200} showCount rows={3} placeholder="描述团队负责的工作和业务目标" value={description} onChange={event => setDescription(event.target.value)}/></label>
            <div><strong>团队职责 <small>（可多选）</small></strong><Checkbox.Group className="etc-duties" options={duties} value={selectedDuties} onChange={setDuties}/></div>
          </>}
          {step === 1 && <>
            <div>
              <strong id="etc-app-label">选择业务应用 {type === '业务团队' && <b>*</b>}</strong>
              <p className="etc-field-hint">将团队绑定到一个或多个业务应用，确定团队的服务范围和业务场景。</p>
              <div className="etc-apps" role="group" aria-labelledby="etc-app-label">
                {apps.map((app,index) => {
                  const AppIcon = icons[index === 4 ? 7 : index];
                  const checked = appIds.includes(index);
                  return <Checkbox key={app} className="etc-app-card" checked={checked} onChange={event => setAppIds(current => event.target.checked ? [...current,index] : current.filter(id => id !== index))}>
                    <span className="etc-app-icon" data-app={index}><AppIcon/></span>
                    <strong>{index === 4 ? '通用办公' : app}</strong>
                    <small>{appDescriptions[index]}</small>
                  </Checkbox>;
                })}
              </div>
            </div>
            <div className="etc-service">
              <strong>服务范围配置</strong>
              <div><strong id="etc-channels">服务渠道 <InfoCircleOutlined title="团队对外提供服务的入口"/></strong><Checkbox.Group aria-labelledby="etc-channels" className="etc-duties" options={channels} value={selectedChannels} onChange={setChannels}/></div>
              <div><strong id="etc-scenes">服务场景 <InfoCircleOutlined title="团队负责的业务场景"/></strong><Checkbox.Group aria-labelledby="etc-scenes" className="etc-duties" options={duties.slice(0, 5)} value={scenes} onChange={setScenes}/></div>
            </div>
            <Collapse className="etc-advanced" defaultActiveKey={['advanced']} items={[{key:'advanced',label:'高级配置（可选）',children:<div className="etc-advanced-fields">
              <label><strong>服务 SLA</strong><Select aria-label="服务 SLA" value={sla} onChange={setSla} options={slaOptions.map(value => ({label:value,value}))}/></label>
            </div>}]}/>
          </>}
          {step === 2 && <EmployeeTeamMembers value={selection} onChange={setSelection} candidates={candidates}/>}
          {step === 3 && <div className="et-review">
            <strong>{name} · {t('aiTeams.memberCount {{v0}}', { v0: selection.members.length })}</strong>
            <span>{t('aiTeams.executor')} · {selection.members.find(item => item.id === selection.executor)?.name}</span>
            <span>{isReception(selection.executor) ? t('实时客服团队') : selection.members.find(item => item.id === selection.executor)?.available ? [t('aiTeams.ready'), options.agents.find(agent => agent.id === selection.executor)?.engine_label].filter(Boolean).join(' · ') : t('aiTeams.cliHint')}</span>
          </div>}
          {step === 3 && <EmployeeTeamOwner kind={ownerKind} onKindChange={setOwnerKind} owner={owner}
            onOwnerChange={ownerKind === 'ai' ? setAiOwner : setHumanOwner}
            members={selection.members} owners={options.owners}/>}
          <footer>
            <Button onClick={onCancel}>取消</Button>
            {step > 0 && <Button onClick={() => setStep(step - 1)}>上一步：{stages[step - 1][0]}</Button>}
            <Button type="primary" htmlType="submit" loading={busy} disabled={!canContinue}>{step === 3 ? <>{initial ? t("保存") : "完成创建"} <CheckOutlined/></> : <>下一步：{stages[step + 1][0]} <ArrowRightOutlined/></>}</Button>
          </footer>
        </form>
      </div>
      <aside className="etc-aside">
        <div className="etc-art" aria-hidden="true"><i/><i/><i/><img src="/assets/skills/skill-guide-robot.png" alt=""/></div>
        <article className="etd-panel"><h2>创建流程</h2><ol>{stages.map(([title,hint],index) => <li key={title} data-current={index === step}><span data-completed={index < step}>{index < step ? "✓" : index+1}</span><div><strong>{title}</strong><small>{hint}</small></div></li>)}</ol></article>
        <article className="etd-panel"><h2><InfoCircleOutlined/> {step === 1 ? '业务绑定说明' : step === 2 ? '成员选择建议' : step === 3 ? '负责人说明' : '创建提示'}</h2>{step === 1 ? <ul><li>可选择一个或多个业务应用。</li><li>服务渠道决定团队对外提供服务的入口。</li><li>服务场景明确团队的工作范围。</li><li>通过 SLA 记录响应目标。</li></ul> : step === 2 ? <ul><li>建议根据团队职责选择 3–8 名核心成员。</li><li>为每位成员设置明确的岗位和职责。</li><li>默认执行员工须从已选成员中指定。</li></ul> : step === 3 ? <ul><li>负责人负责团队协同、任务分配和运行监督。</li><li>可选择已加入团队的 AI 员工或企业目录中的员工。</li></ul> : <ul><li>在「AI 员工管理」中创建可供选择的团队成员。</li><li>团队可绑定一个或多个业务应用。</li><li>根据业务分工设置团队职责。</li><li>创建后可在团队详情派发任务和查看执行记录。</li></ul>}</article>
      </aside>
    </div>
  </section>;
}
