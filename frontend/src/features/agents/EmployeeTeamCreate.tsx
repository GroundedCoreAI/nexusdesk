import { useState } from 'react';
import { AppstoreOutlined, CheckOutlined, ArrowLeftOutlined, ArrowRightOutlined, BarChartOutlined, BookOutlined, CodeOutlined, CustomerServiceOutlined, EditOutlined, InfoCircleOutlined, ProfileOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import { Button, Checkbox, Collapse, Dropdown, Input, Radio, Select, Steps } from 'antd';
import type { Team } from './EmployeeTeamsPage';
import { EmployeeTeamMembers, type MemberSelection } from './EmployeeTeamMembers';
import { EmployeeTeamOwner, defaultOwnerPermissions, type OwnerKind } from './EmployeeTeamOwner';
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
const accessOptions = ['使用已绑定应用的知识库、连接器和数据源', '仅使用已绑定应用的知识库', '仅限团队自身资源'];
const iconLabels = ['客服','财务','销售','研发','分析','知识','风控','通用'];

export function EmployeeTeamCreate({ apps, onCancel, onCreate }: {
  apps: string[]; onCancel: () => void; onCreate: (team: Omit<Team, 'id'>) => void;
}) {
  const [step, setStep] = useState(0);
  const [name, setName] = useState('');
  const [identifier, setIdentifier] = useState('');
  const [description, setDescription] = useState('');
  const [type, setType] = useState('业务团队');
  const [icon, setIcon] = useState(0);
  const [selectedDuties, setDuties] = useState<string[]>([]);
  const [appIds, setAppIds] = useState<number[]>([]);
  const [selectedChannels, setChannels] = useState(channels.slice(0, 3));
  const [scenes, setScenes] = useState(duties.slice(0, 4));
  const [sla, setSla] = useState(slaOptions[0]);
  const [access, setAccess] = useState(accessOptions[0]);
  const [selection, setSelection] = useState<MemberSelection>({ members: [], executor: '', collaboration: '各司其职' });
  const memberNames = selection.members.map(member => member.name);
  const [ownerKind, setOwnerKind] = useState<OwnerKind>('ai');
  const [aiOwner, setAiOwner] = useState('');
  const [humanOwner, setHumanOwner] = useState('');
  const [ownerPermissions, setOwnerPermissions] = useState(defaultOwnerPermissions);
  const owner = ownerKind === 'ai' ? aiOwner : humanOwner;
  const Icon = icons[icon];
  const validIdentifier = !identifier.trim() || /^[a-z0-9]+(?:[-_][a-z0-9]+)*$/i.test(identifier.trim());
  const canContinue = [Boolean(name.trim() && description.trim() && validIdentifier), type === '通用团队' || appIds.length > 0, selection.members.length > 0, Boolean(owner)][step];

  function advance() {
    if (!canContinue) return;
    if (step < stages.length - 1) {
      if (step === 2 && !memberNames.includes(aiOwner)) setAiOwner(memberNames[0] ?? '');
      setStep(step + 1);
      return;
    }
    const orderedMembers = selection.members.map(({name: member, role, responsibility}) => [member, role, responsibility, '调试中', '0']);
    onCreate({ name: name.trim(), identifier: identifier.trim(), description: description.trim(), type, icon, duties: selectedDuties, appIds, app: appIds[0] ?? apps.length - 1, scope: scenes.join('、') || description.trim(), channels: selectedChannels, sla, dataAccess: access, owner, ownerKind, ownerPermissions, mine: owner === '张晓雯', memberRows: orderedMembers, members: orderedMembers.length, tasks: '0', status: '调试中', executor: selection.executor, collaboration: selection.collaboration });

  }

  return <section className="employee-teams etc">
    <header className="et-hero etc-hero"><div>
      <div><Button type="text" aria-label="返回员工团队" icon={<ArrowLeftOutlined/>} onClick={onCancel}/> AI 员工 / <Button type="link" onClick={onCancel}>员工团队</Button> / 创建员工团队</div>
      <h1>创建员工团队</h1><p>通过四个步骤完成团队创建，组织 AI 员工并明确分工协作</p>
    </div></header>
    <div className="etc-layout">
      <div className="etc-main">
        <div className="etd-panel etc-steps"><Steps current={step} items={stages.map(([title]) => ({title}))}/></div>
        <form className="etd-panel etc-form" onSubmit={event => { event.preventDefault(); advance(); }}>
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
              <label><strong>业务数据权限</strong><Select aria-label="业务数据权限" value={access} onChange={setAccess} options={accessOptions.map(value => ({label:value,value}))}/></label>
            </div>}]}/>
          </>}
          {step === 2 && <EmployeeTeamMembers value={selection} onChange={setSelection}/>}
          {step === 3 && <EmployeeTeamOwner kind={ownerKind} onKindChange={setOwnerKind} owner={owner}
            onOwnerChange={ownerKind === 'ai' ? setAiOwner : setHumanOwner}
            members={selection.members} permissions={ownerPermissions} onPermissionsChange={setOwnerPermissions}/>}
          <footer>
            <Button onClick={onCancel}>取消</Button>
            {step > 0 && <Button onClick={() => setStep(step - 1)}>上一步：{stages[step - 1][0]}</Button>}
            <Button type="primary" htmlType="submit" disabled={!canContinue}>{step === 3 ? <>完成创建 <CheckOutlined/></> : <>下一步：{stages[step + 1][0]} <ArrowRightOutlined/></>}</Button>
          </footer>
        </form>
      </div>
      <aside className="etc-aside">
        <div className="etc-art" aria-hidden="true"><i/><i/><i/><img src="/assets/skills/skill-guide-robot.png" alt=""/></div>
        <article className="etd-panel"><h2>创建流程</h2><ol>{stages.map(([title,hint],index) => <li key={title} data-current={index === step}><span data-completed={index < step}>{index < step ? "✓" : index+1}</span><div><strong>{title}</strong><small>{hint}</small></div></li>)}</ol></article>
        <article className="etd-panel"><h2><InfoCircleOutlined/> {step === 1 ? '业务绑定说明' : step === 2 ? '成员选择建议' : step === 3 ? '负责人说明' : '创建提示'}</h2>{step === 1 ? <ul><li>可选择一个或多个业务应用。</li><li>服务渠道决定团队对外提供服务的入口。</li><li>服务场景明确团队的工作范围。</li><li>通过 SLA 和业务数据权限设置响应目标与数据访问范围。</li></ul> : step === 2 ? <ul><li>建议根据团队职责选择 3–8 名核心成员。</li><li>为每位成员设置明确的岗位和职责。</li><li>默认执行员工须从已选成员中指定。</li><li>可按团队工作方式选择协作策略。</li></ul> : step === 3 ? <ul><li>负责人负责团队协同、任务分配和运行监督。</li><li>可选择已加入团队的 AI 员工或模拟企业员工。</li><li>为负责人配置所需的团队内管理权限。</li></ul> : <ul><li>在「AI 员工管理」中创建可供选择的团队成员。</li><li>团队可绑定一个或多个业务应用。</li><li>根据业务分工设置团队职责。</li><li>创建后可在团队详情查看协作策略和资源权限。</li></ul>}</article>
      </aside>
    </div>
  </section>;
}
