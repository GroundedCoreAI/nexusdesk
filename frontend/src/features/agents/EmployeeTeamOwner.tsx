import { useState } from 'react';
import { ProfileOutlined, SearchOutlined, UserOutlined } from '@ant-design/icons';
import { Empty, Input, Radio } from 'antd';
import type { TeamCandidate } from './employeeTeamTypes';
import { AvatarImage } from '../../shared/components/AvatarImage';

const robot = '/assets/skills/skill-guide-robot.png';
export type OwnerKind = 'ai' | 'human';

export function EmployeeTeamOwner({ kind, onKindChange, owner, onOwnerChange, members, owners }: {
  kind: OwnerKind;
  onKindChange: (kind: OwnerKind) => void;
  owner: string;
  onOwnerChange: (owner: string) => void;
  members: TeamCandidate[];
  owners: { id: string; name: string }[];
}) {
  const [query, setQuery] = useState('');
  const ai = kind === 'ai';
  const candidates = ai ? members : owners.map(item => ({
    ...item, role: '', responsibility: '', tag: '', avatar_url: undefined as string | undefined,
  }));
  const selected = candidates.find(candidate => candidate.id === owner);
  const search = query.trim().toLowerCase();
  const filtered = candidates.filter(candidate => [candidate.name,candidate.role,candidate.tag,candidate.responsibility]
    .some(text => text.toLowerCase().includes(search)));
  const avatar = ai ? <img src={robot} alt=""/> : <UserOutlined/>;

  return <div className="etc-owner">
    <p className="etc-field-hint">指定团队的负责人，负责团队的日常管理、任务协调与运行监督。</p>
    <Radio.Group aria-label="负责人类型" className="etc-owner-types" value={kind} onChange={event => {setQuery('');onKindChange(event.target.value);}}>
      <Radio value="ai"><span className="etc-owner-avatar"><img src={robot} alt=""/></span><span><strong>AI 员工担任</strong><small>由 AI 员工负责任务分配、协作协调与日常进度跟踪。</small></span></Radio>
      <Radio value="human"><span className="etc-owner-avatar"><UserOutlined/></span><span><strong>人工负责人</strong><small>由企业员工负责业务目标、运行策略与团队管理。</small></span></Radio>
    </Radio.Group>
    <div className="etc-owner-columns">
      <section className="etc-member-panel etc-owner-picker">
        <h3>{ai ? '选择 AI 员工负责人' : '选择人工负责人'} <b>*</b></h3>
        <Input aria-label="搜索负责人" prefix={<SearchOutlined/>} allowClear placeholder={ai ? '搜索 AI 员工名称、岗位或能力…' : '搜索员工姓名、岗位或职责…'} value={query} onChange={event => setQuery(event.target.value)}/>
        <Radio.Group aria-label="负责人候选列表" className="etc-owner-candidates" value={owner} onChange={event => onOwnerChange(event.target.value)}>
          {filtered.map(candidate => <Radio key={candidate.id} value={candidate.id}><span className="etc-candidate"><span className="etc-owner-avatar"><AvatarImage url={candidate.avatar_url} fallback={avatar}/></span><strong>{candidate.name}</strong><span className="etc-member-tag">{candidate.tag}</span><small title={candidate.responsibility}>{candidate.responsibility}</small></span></Radio>)}
        </Radio.Group>
        {!filtered.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="没有符合条件的负责人"/>}
      </section>
      <section className="etc-member-panel etc-owner-preview">
        {selected ? <>
          <div className="etc-owner-identity"><span className="etc-owner-avatar"><AvatarImage url={selected.avatar_url} fallback={avatar}/></span><div><h3>{selected.name}</h3><span className="etc-member-tag">{ai ? 'AI 员工' : '企业员工'}</span></div></div>
          <dl><dt><UserOutlined/> 岗位角色</dt><dd>{selected.role}</dd><dt><ProfileOutlined/> 核心能力</dt><dd>{selected.responsibility}</dd>
          </dl>
        </> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="选择负责人后查看详情和权限"/>}
      </section>
    </div>
  </div>;
}
