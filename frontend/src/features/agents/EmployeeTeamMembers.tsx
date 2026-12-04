import { useState } from 'react';
import { DeleteOutlined, SearchOutlined, SettingOutlined } from '@ant-design/icons';
import { Button, Checkbox, Empty, Input, Modal, Pagination, Radio, Select } from 'antd';

const robot = '/assets/skills/skill-guide-robot.png';
const limit = 10;
const pageSize = 8;

export const employeeCandidates = [
  ['AI 客服主管','团队主管','团队协调、任务分配、复杂问题处理','主管'],
  ['智能客服专员','客服专员','客户咨询解答、订单查询、信息引导','客服'],
  ['售后服务专员','售后专员','退换货处理、售后进度跟踪、方案建议','售后'],
  ['投诉处理专员','投诉专员','客户投诉受理、原因分析与解决','投诉'],
  ['服务质检专员','质检专员','会话质量评估、服务优化建议','质检'],
  ['知识运营专员','知识专员','知识库维护、内容更新与优化','知识'],
  ['数据分析专员','分析专员','服务数据分析、客户行为洞察','分析'],
  ['客户关怀专员','关怀专员','客户回访、满意度跟踪与关怀','关怀'],
  ['订单跟踪专员','客服专员','订单进度查询、异常提醒','客服'],
  ['退换货专员','售后专员','核验退换货条件并跟进进度','售后'],
  ['服务培训专员','质检专员','整理质检案例和培训建议','质检'],
  ['反馈分析专员','分析专员','汇总反馈、识别服务趋势','分析'],
  ['知识审核专员','知识专员','审核知识条目和更新记录','知识'],
  ['会员服务专员','客服专员','会员权益解答和资料维护','客服'],
  ['投诉回访专员','投诉专员','跟踪处理结果和客户反馈','投诉'],
  ['客户续约专员','关怀专员','跟进续约提醒和需求','关怀'],
  ['服务运营主管','团队主管','协调服务计划与排班','主管'],
  ['产品咨询专员','客服专员','解答产品功能和使用问题','客服'],
].map(([name, role, responsibility, tag]) => ({name, role, responsibility, tag}));

type Member = Pick<(typeof employeeCandidates)[number], 'name' | 'role' | 'responsibility'>;
export type MemberSelection = { members: Member[]; executor: string; collaboration: string };
const roles = Array.from(new Set(employeeCandidates.map(candidate => candidate.role))).map(value => ({value,label:value}));
const collaborationModes = [
  ['各司其职','按职责分工处理'],
  ['主管协调','由主管统一分配任务'],
  ['协同执行','多成员联合处理复杂任务'],
];

export function EmployeeTeamMembers({ value, onChange }: { value: MemberSelection; onChange: (value: MemberSelection) => void }) {
  const [query, setQuery] = useState('');
  const [role, setRole] = useState<string>();
  const [page, setPage] = useState(1);
  const [batchOpen, setBatchOpen] = useState(false);
  const [batchRole, setBatchRole] = useState<string>();
  const { members, executor, collaboration } = value;
  const search = query.trim().toLowerCase();
  const filtered = employeeCandidates.filter(candidate => (!role || candidate.role === role) &&
    [candidate.name,candidate.tag,candidate.role,candidate.responsibility].some(text => text.toLowerCase().includes(search)));

  function toggle(member: Member, checked: boolean) {
    if (checked && members.length >= limit) return;
    const next = checked ? [...members, member] : members.filter(item => item.name !== member.name);
    onChange({...value, members: next, executor: next.some(item => item.name === executor) ? executor : next[0]?.name ?? ''});
  }

  function update(member: Member) {
    onChange({...value,members:members.map(item => item.name === member.name ? member : item)});
  }

  return <div className="etc-member-step">
    <p className="etc-field-hint">从已有的 AI 员工中选择团队成员，并设置其在团队中的岗位与职责。</p>
    <div className="etc-member-columns">
      <section className="etc-member-panel">
        <h3>可选 AI 员工（{employeeCandidates.length}）</h3>
        <div className="etc-member-filters"><Input aria-label="搜索员工" prefix={<SearchOutlined/>} allowClear placeholder="搜索员工名称、能力或标签…" value={query} onChange={event => {setQuery(event.target.value);setPage(1);}}/><Select aria-label="筛选员工岗位" placeholder="全部岗位" allowClear options={roles} value={role} onChange={next => {setRole(next);setPage(1);}}/></div>
        <div className="etc-candidates">
          {filtered.length === 0 && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="未找到匹配的员工"/>}
          {filtered.slice((page-1)*pageSize,page*pageSize).map(candidate => {
            const checked = members.some(item => item.name === candidate.name);
            return <Checkbox key={candidate.name} checked={checked} disabled={!checked && members.length >= limit} onChange={event => toggle(candidate,event.target.checked)}>
              <span className="etc-candidate"><img src={robot} alt=""/><strong>{candidate.name}</strong><span className="etc-member-tag">{candidate.tag}</span><small title={candidate.responsibility}>{candidate.responsibility}</small></span>
            </Checkbox>;
          })}
        </div>
        <div className="etc-member-pages"><span>共 {filtered.length} 条</span><Pagination size="small" current={page} pageSize={pageSize} total={filtered.length} showSizeChanger={false} onChange={setPage}/></div>
      </section>
      <div className="etc-member-right">
        <section className="etc-member-panel">
          <div className="etc-member-heading"><h3>已选团队成员（{members.length}/{limit}）</h3><Button type="link" icon={<SettingOutlined/>} disabled={!members.length} onClick={() => {setBatchRole(undefined);setBatchOpen(true);}}>批量设置</Button></div>
          {members.length ? <div className="etc-member-table">
            <div className="etc-member-row etc-member-header"><span>成员</span><span>团队岗位 <b>*</b></span><span>职责说明</span><span/></div>
            {members.map(member => <div className="etc-member-row" key={member.name}>
              <span className="etc-assigned"><img src={robot} alt=""/><strong>{member.name}</strong></span>
              <Select size="small" aria-label={member.name+'团队岗位'} value={member.role} options={roles} onChange={next => update({...member,role:next})}/>
              <Input variant="borderless" size="small" maxLength={100} aria-label={member.name+'职责说明'} value={member.responsibility} onChange={event => update({...member,responsibility:event.target.value})}/>
              <Button size="small" type="text" icon={<DeleteOutlined/>} aria-label={'移除'+member.name} onClick={() => toggle(member,false)}/>
            </div>)}
          </div> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="请从左侧选择成员"/>}
        </section>
        <section className="etc-member-panel etc-member-config">
          <h3>团队配置</h3>
          <div><strong>默认执行员工</strong><div><Select aria-label="默认执行员工" placeholder="选择默认执行员工" value={executor || undefined} disabled={!members.length} options={members.map(({name}) => ({label:name,value:name}))} onChange={next => onChange({...value,executor:next})}/><small>未指定执行人时，优先由该员工处理任务。</small></div></div>
          <div><strong>成员协作方式</strong><Radio.Group value={collaboration} onChange={event => onChange({...value,collaboration:event.target.value})}>{collaborationModes.map(([mode,hint]) => <Radio key={mode} value={mode}>{mode}<small>（{hint}）</small></Radio>)}</Radio.Group></div>
        </section>
      </div>
    </div>
    <Modal title="批量设置团队岗位" open={batchOpen} onCancel={() => setBatchOpen(false)} okText="应用" cancelText="取消" okButtonProps={{disabled:!batchRole}} onOk={() => {
      if (batchRole) onChange({...value,members:members.map(member => ({...member,role:batchRole}))});
      setBatchOpen(false);
    }}><Select style={{width:'100%'}} aria-label="批量团队岗位" placeholder="选择适用于所有已选成员的岗位" value={batchRole} options={roles} onChange={setBatchRole}/></Modal>
  </div>;
}
