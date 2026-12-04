import { useState } from 'react';
import { AppstoreOutlined, ProfileOutlined, SearchOutlined, UserOutlined } from '@ant-design/icons';
import { Checkbox, Empty, Input, Radio } from 'antd';
import { employeeCandidates } from './EmployeeTeamMembers';

const robot = '/assets/skills/skill-guide-robot.png';
export type OwnerKind = 'ai' | 'human';

const permissions = [
  ['团队成员管理','增减成员、岗位分配'],
  ['任务分配与流转','任务指派、转交、协同'],
  ['团队运行监控','任务进度、异常处理'],
  ['运行策略调整','工作规则、优先级配置'],
];
export const defaultOwnerPermissions = permissions.map(([label]) => label);

const humans = [
  {name:'张晓雯',role:'运营经理',responsibility:'业务目标管理、运行策略与团队协作',tag:'运营'},
  {name:'李明',role:'客服主管',responsibility:'服务团队管理、质量监督与异常协调',tag:'客服'},
  {name:'陈雨',role:'业务负责人',responsibility:'业务规划、任务协调与指标跟踪',tag:'业务'},
];

export function EmployeeTeamOwner({ kind, onKindChange, owner, onOwnerChange, members, permissions: selectedPermissions, onPermissionsChange }: {
  kind: OwnerKind;
  onKindChange: (kind: OwnerKind) => void;
  owner: string;
  onOwnerChange: (owner: string) => void;
  members: { name: string; role: string; responsibility: string }[];
  permissions: string[];
  onPermissionsChange: (permissions: string[]) => void;
}) {
  const [query, setQuery] = useState('');
  const ai = kind === 'ai';
  const candidates = ai ? members.map(member => ({
    ...member, tag: employeeCandidates.find(candidate => candidate.name === member.name)?.tag ?? member.role,
  })) : humans;
  const selected = candidates.find(candidate => candidate.name === owner);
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
          {filtered.map(candidate => <Radio key={candidate.name} value={candidate.name}><span className="etc-candidate"><span className="etc-owner-avatar">{avatar}</span><strong>{candidate.name}</strong><span className="etc-member-tag">{candidate.tag}</span><small title={candidate.responsibility}>{candidate.responsibility}</small></span></Radio>)}
        </Radio.Group>
        {!filtered.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="没有符合条件的负责人"/>}
      </section>
      <section className="etc-member-panel etc-owner-preview">
        {selected ? <>
          <div className="etc-owner-identity"><span className="etc-owner-avatar">{avatar}</span><div><h3>{selected.name}</h3><span className="etc-member-tag">{ai ? 'AI 员工' : '企业员工'}</span></div><span className="et-status">{ai ? '运行中' : '在职'}</span></div>
          <dl><dt><UserOutlined/> 岗位角色</dt><dd>{selected.role}</dd><dt><ProfileOutlined/> 核心能力</dt><dd>{selected.responsibility}</dd>
            {ai && <><dt><AppstoreOutlined/> 关联模型</dt><dd>Qwen3-32B</dd><dt><ProfileOutlined/> 版本</dt><dd>v1.4.0</dd></>}
          </dl>
          <div className="etc-owner-permissions"><strong>负责人权限（团队内）</strong>
            <Checkbox.Group aria-label="负责人权限" options={permissions.map(([value,hint]) => ({value,label:`${value}（${hint}）`}))} value={selectedPermissions} onChange={onPermissionsChange}/>
          </div>
        </> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="选择负责人后查看详情和权限"/>}
      </section>
    </div>
  </div>;
}
