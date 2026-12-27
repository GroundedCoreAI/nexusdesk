import { useState } from 'react';
import { ApartmentOutlined, ArrowRightOutlined, EditOutlined, NodeIndexOutlined, PlusOutlined, ProfileOutlined, SafetyCertificateOutlined, TeamOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { Button, Empty, Input, Modal, Radio, Select, Switch } from 'antd';

const robot = '/assets/skills/skill-guide-robot.png';
const modes = [
  { value: '各司其职', label: '独立执行', hint: '由指定员工直接处理任务，适合标准、单一的业务。', icon: ThunderboltOutlined },
  { value: '协同执行', label: '员工转交协作', hint: '员工按规则将任务转交给更合适的成员。', icon: TeamOutlined },
  { value: '主管协调', label: '主管协调（多员工协作）', hint: '由团队主管拆解、分配任务并协调执行，适合复杂任务。', icon: ApartmentOutlined },
];
const settingsLabels = [
  ['任务超时转交','超时 5 分钟自动转交给团队主管'],
  ['复杂任务识别','自动识别多步骤复杂任务并协调执行'],
  ['人工升级策略','连续 2 次失败或风险评分 ≥ 80 时人工介入'],
];
type Rule = { name: string; condition: string; employee: string; enabled: boolean };
type Handoff = { from: string; to: string; condition: string };
export type CollaborationConfig = { active: boolean; rules: Rule[]; handoffs: Handoff[]; settings: boolean[] };
const nav = [{id:'strategy',label:'协作策略',icon:NodeIndexOutlined},{id:'rules',label:'任务分配规则',icon:ProfileOutlined},{id:'handoffs',label:'员工转交关系',icon:TeamOutlined},{id:'flow',label:'协作流程',icon:ApartmentOutlined},{id:'settings',label:'异常与升级',icon:SafetyCertificateOutlined}];

export function EmployeeTeamCollaboration({ members, service, config, mode, executor, onChange, onMode, onExecutor }: {
  members: string[];
  service: boolean;
  config?: CollaborationConfig;
  mode?: string;
  executor?: string;
  onChange: (config: CollaborationConfig) => void;
  onMode: (mode: string) => void;
  onExecutor: (executor: string) => void;
}) {
  const value = config ?? {
    active: true, settings: [true,true,true],
    rules: service ? [
      ['客户咨询处理','意图 = 咨询','智能客服专员'],['售后服务处理','意图 = 售后 / 退款 / 退货','售后服务专员'],
      ['投诉受理处理','意图 = 投诉 / 不满','投诉处理专员'],['服务质量抽检','任务类型 = 质检','服务质检专员'],
    ].filter(row => members.includes(row[2])).map(([name,condition,employee]) => ({name,condition,employee,enabled:true})) : [],
    handoffs: service ? [
      ['智能客服专员','售后服务专员','涉及售后、退换货问题'],
      ['售后服务专员','投诉处理专员','客户表达不满、投诉或纠纷'],
      ['任意员工','AI 客服主管','超出权限、复杂问题或需人工介入'],
    ].filter(([from,to]) => (from === '任意员工' || members.includes(from)) && members.includes(to)).map(([from,to,condition]) => ({from,to,condition})) : [],
  };
  const [section, setSection] = useState('strategy');
  const [rule, setRule] = useState<Rule>();
  const [handoffs, setHandoffs] = useState<Handoff[]>();
  const employeeOptions = members.map(employee => ({label:employee,value:employee}));
  const defaultExecutor = members.includes(executor ?? '') ? executor : service && members.includes('智能客服专员') ? '智能客服专员' : members[0];

  return <div className="etd-collab">
    <aside className="etd-panel etd-collab-nav" aria-label="协作配置导航">{nav.map(({id,label,icon:Icon}) => <Button key={id} type="text" icon={<Icon/>} aria-current={section === id ? 'location' : undefined} onClick={event => {
      setSection(id);
      event.currentTarget.closest('.etd-collab')?.querySelector('[data-section="'+id+'"]')?.scrollIntoView({block:'nearest'});
    }}>{label}</Button>)}</aside>
    <div className="etd-collab-main">
      <section className="etd-panel" data-section="strategy">
        <div className="etd-heading"><h2>协作策略</h2><span className="etd-collab-hint">配置团队内 AI 员工的协作方式、任务分配、转交规则和协同流程。</span><label className="etd-collab-toggle">启用团队协作 <Switch aria-label="启用团队协作" checked={value.active} onChange={active => onChange({...value,active})}/></label></div>
        <div className="etd-collab-mode"><strong>协作模式</strong><Radio.Group aria-label="协作模式" value={mode ?? (service ? '协同执行' : '各司其职')} disabled={!value.active} onChange={event => onMode(event.target.value)}>
          {modes.map(({value:modeValue,label,hint,icon:Icon}) => <Radio key={modeValue} value={modeValue}><span className="etd-collab-mode-content"><span className="et-icon"><Icon/></span><span><strong>{label}</strong><small>{hint}</small></span></span></Radio>)}
        </Radio.Group></div>
        <div className="etd-collab-row">
          <section className="etd-collab-box" data-section="rules"><div className="etd-heading"><h3>任务分配规则</h3><Button size="small" type="link" icon={<PlusOutlined/>} disabled={!value.active || !members.length} onClick={() => setRule({name:'',condition:'',employee:defaultExecutor ?? '',enabled:true})}>新增规则</Button></div>
            <p>根据任务类型、客户意图或业务条件分配任务。</p>
            {value.rules.length ? <div className="etd-table-wrap"><table><thead><tr>{['规则名称','触发条件','执行员工','优先级','状态'].map(label => <th key={label}>{label}</th>)}</tr></thead><tbody>
              {value.rules.map((item,index) => <tr key={index}><td>{item.name}</td><td><span className="etd-role">{item.condition}</span></td><td><img src={robot} alt=""/>{item.employee}</td><td>{index+1}</td><td><Switch size="small" aria-label={item.name+'状态'} disabled={!value.active} checked={item.enabled} onChange={enabled => onChange({...value,rules:value.rules.map((entry,i) => i === index ? {...entry,enabled} : entry)})}/></td></tr>)}
            </tbody></table></div> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无分配规则"/>}
          </section>
          <section className="etd-collab-box" data-section="handoffs"><div className="etd-heading"><h3>员工转交关系</h3><Button size="small" type="link" icon={<EditOutlined/>} disabled={!value.active || !members.length} onClick={() => setHandoffs(value.handoffs)}>编辑关系</Button></div>
            <p>配置团队成员之间的任务转交条件。</p>
            {value.handoffs.length ? value.handoffs.map((item,index) => <div key={index} className="etd-handoff"><strong><img src={robot} alt=""/>{item.from}</strong><small>转交给 <ArrowRightOutlined/></small><span><strong>{item.to}</strong><small>条件：{item.condition}</small></span></div>) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无转交关系"/>}
          </section>
        </div>
      </section>
      <div className="etd-collab-row etd-collab-bottom">
        <section className="etd-panel" data-section="flow"><h2>协作流程（示例）</h2><p>以典型任务处理为例，展示团队协作流程。</p>
          <div className="etd-flow"><span>用户请求</span><ArrowRightOutlined/><span>意图识别</span><ArrowRightOutlined/><span>任务分配</span><ArrowRightOutlined/><div>{(service ? ['智能客服专员','售后服务专员'].filter(name => members.includes(name)) : members.slice(0,2)).map(name => <span key={name}><img src={robot} alt=""/>{name}</span>)}{!members.length && <span>待分配</span>}</div><ArrowRightOutlined/><span>结果汇总</span><ArrowRightOutlined/><span>回复用户</span></div>
        </section>
        <section className="etd-panel etd-collab-settings" data-section="settings"><h2>协作设置</h2>
          <label><strong>默认执行员工</strong><Select aria-label="默认执行员工" value={defaultExecutor} options={employeeOptions} disabled={!value.active || !members.length} onChange={onExecutor} placeholder="选择员工"/></label>
          {settingsLabels.map(([label,hint],index) => <label key={label}><strong>{label}</strong><span><Switch size="small" aria-label={label} disabled={!value.active} checked={value.settings[index]} onChange={checked => onChange({...value,settings:value.settings.map((setting,i) => i === index ? checked : setting)})}/> {hint}</span></label>)}
        </section>
      </div>
    </div>
    <Modal title="新增任务分配规则" open={Boolean(rule)} okText="保存" cancelText="取消" onCancel={() => setRule(undefined)} okButtonProps={{disabled:!rule?.name.trim() || !rule.condition.trim() || !rule.employee}} onOk={() => {
      if (rule?.name.trim() && rule.condition.trim() && rule.employee) onChange({...value,rules:[...value.rules,{...rule,name:rule.name.trim(),condition:rule.condition.trim()}]});
      setRule(undefined);
    }}>{rule && <div className="etd-collab-form"><Input aria-label="规则名称" placeholder="规则名称" value={rule.name} onChange={event => setRule({...rule,name:event.target.value})}/><Input aria-label="触发条件" placeholder="触发条件" value={rule.condition} onChange={event => setRule({...rule,condition:event.target.value})}/><Select aria-label="执行员工" value={rule.employee} options={employeeOptions} onChange={employee => setRule({...rule,employee})}/></div>}</Modal>
    <Modal title="编辑员工转交关系" open={Boolean(handoffs)} okText="保存" cancelText="取消" onCancel={() => setHandoffs(undefined)} okButtonProps={{disabled:handoffs?.some(item => !item.to || item.from === item.to || !item.condition.trim())}} onOk={() => {
      if (handoffs) onChange({...value,handoffs:handoffs.map(item => ({...item,condition:item.condition.trim()}))});
      setHandoffs(undefined);
    }}>{handoffs && <div className="etd-collab-form">{handoffs.map((item,index) => <div className="etd-handoff-editor" key={index}>
      <Select aria-label="来源员工" value={item.from} options={[{label:'任意员工',value:'任意员工'},...employeeOptions]} onChange={from => setHandoffs(handoffs.map((entry,i) => i === index ? {...entry,from} : entry))}/>
      <Select aria-label="接收员工" value={item.to || undefined} options={employeeOptions} onChange={to => setHandoffs(handoffs.map((entry,i) => i === index ? {...entry,to} : entry))}/>
      <Input aria-label="转交条件" placeholder="转交条件" value={item.condition} onChange={event => setHandoffs(handoffs.map((entry,i) => i === index ? {...entry,condition:event.target.value} : entry))}/>
      <Button danger onClick={() => setHandoffs(handoffs.filter((_,i) => i !== index))}>移除</Button>
    </div>)}<Button icon={<PlusOutlined/>} onClick={() => setHandoffs([...handoffs,{from:'任意员工',to:defaultExecutor ?? '',condition:''}])}>添加关系</Button></div>}</Modal>
  </div>;
}
