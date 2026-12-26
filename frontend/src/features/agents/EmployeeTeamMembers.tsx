import { useState } from 'react';
import { DeleteOutlined, SearchOutlined, SettingOutlined } from '@ant-design/icons';
import { Button, Checkbox, Empty, Input, Modal, Pagination, Select } from 'antd';
import { t } from '../../i18n/index';
import type { TeamCandidate } from './employeeTeamTypes';
import { AvatarImage } from '../../shared/components/AvatarImage';

const robot = '/assets/skills/skill-guide-robot.png';
const limit = 10;
const pageSize = 8;

export type MemberSelection = { members: TeamCandidate[]; executor: string };
export function EmployeeTeamMembers({ value, onChange, candidates }: { value: MemberSelection; onChange: (value: MemberSelection) => void; candidates: TeamCandidate[] }) {
  const [query, setQuery] = useState('');
  const [role, setRole] = useState<string>();
  const [page, setPage] = useState(1);
  const [batchOpen, setBatchOpen] = useState(false);
  const [batchRole, setBatchRole] = useState<string>();
  const { members, executor } = value;
  const search = query.trim().toLowerCase();
  const roles = [...new Set([...candidates, ...members].map(candidate => candidate.role))]
    .map(value => ({ value, label: value }));
  const filtered = candidates.filter(candidate => (!role || candidate.role === role) &&
    [candidate.name,candidate.tag,candidate.role,candidate.responsibility].some(text => text.toLowerCase().includes(search)));

  function toggle(member: TeamCandidate, checked: boolean) {
    if (checked && members.length >= limit) return;
    const next = checked ? [...members, member] : members.filter(item => item.id !== member.id);
    onChange({...value, members: next, executor: next.some(item => item.id === executor) ? executor : !executor && checked && member.available ? member.id : ''});
  }

  function update(member: TeamCandidate) {
    onChange({...value,members:members.map(item => item.id === member.id ? member : item)});
  }

  return <div className="etc-member-step">
    <p className="etc-field-hint">从已有的 AI 员工中选择团队成员，并设置其在团队中的岗位与职责。</p>
    <div className="etc-member-columns">
      <section className="etc-member-panel">
        <h3>可选 AI 员工（{candidates.length}）</h3>
        <div className="etc-member-filters"><Input aria-label="搜索员工" prefix={<SearchOutlined/>} allowClear placeholder="搜索员工名称、能力或标签…" value={query} onChange={event => {setQuery(event.target.value);setPage(1);}}/><Select aria-label="筛选员工岗位" placeholder="全部岗位" allowClear options={roles} value={role} onChange={next => {setRole(next);setPage(1);}}/></div>
        <div className="etc-candidates">
          {filtered.length === 0 && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="未找到匹配的员工"/>}
          {filtered.slice((page-1)*pageSize,page*pageSize).map(candidate => {
            const checked = members.some(item => item.id === candidate.id);
            return <Checkbox key={candidate.id} checked={checked} disabled={!checked && members.length >= limit} onChange={event => toggle(candidate,event.target.checked)}>
              <span className="etc-candidate"><AvatarImage url={candidate.avatar_url} fallback={<img src={robot} alt=""/>}/><strong>{candidate.name}</strong><span className="etc-member-tag">{candidate.tag}</span><small title={candidate.responsibility}>{candidate.responsibility}</small></span>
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
            {members.map(member => <div className="etc-member-row" key={member.id}>
              <span className="etc-assigned"><AvatarImage url={member.avatar_url} fallback={<img src={robot} alt=""/>}/><strong>{member.name}</strong></span>
              <Input size="small" maxLength={128} aria-label={member.name+'团队岗位'} value={member.role} onChange={event => update({...member,role:event.target.value})}/>
              <Input variant="borderless" size="small" maxLength={100} aria-label={member.name+'职责说明'} value={member.responsibility} onChange={event => update({...member,responsibility:event.target.value})}/>
              <Button size="small" type="text" icon={<DeleteOutlined/>} aria-label={'移除'+member.name} onClick={() => toggle(member,false)}/>
            </div>)}
          </div> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="请从左侧选择成员"/>}
        </section>
        <section className="etc-member-panel etc-member-config">
          <h3>团队配置</h3>
          <div><strong>默认执行员工</strong><div><Select aria-label="默认执行员工" placeholder="选择默认执行员工" value={executor || undefined} disabled={!members.length} options={members.map(({id,name,available,tag}) => ({label:name+' · '+tag,value:id,disabled:!available}))} onChange={next => onChange({...value,executor:next})}/><small>{members.find(m => m.id === executor)?.tag.includes('ReAct') ? t('实时客服团队') : t('aiTeams.cliHint')}</small></div></div>
        </section>
      </div>
    </div>
    <Modal title="批量设置团队岗位" open={batchOpen} onCancel={() => setBatchOpen(false)} okText="应用" cancelText="取消" okButtonProps={{disabled:!batchRole}} onOk={() => {
      if (batchRole) onChange({...value,members:members.map(member => ({...member,role:batchRole}))});
      setBatchOpen(false);
    }}><Select style={{width:'100%'}} aria-label="批量团队岗位" placeholder="选择适用于所有已选成员的岗位" value={batchRole} options={roles} onChange={setBatchRole}/></Modal>
  </div>;
}
