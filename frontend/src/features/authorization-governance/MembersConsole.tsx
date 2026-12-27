import { actionPreview } from './actionLabel';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, App, Avatar, Button, Checkbox, Drawer, Dropdown, Empty, Input, Modal, Pagination, Select, Space, Spin, Tabs, Tag } from 'antd';
import {
  ApartmentOutlined, AppstoreOutlined, CheckCircleOutlined, CheckOutlined, CloseOutlined,
  CrownOutlined, DatabaseOutlined, DeleteOutlined, EditOutlined, EllipsisOutlined, FilterOutlined,
  HistoryOutlined, PlusOutlined, ReloadOutlined, SafetyCertificateOutlined, SearchOutlined,
  TeamOutlined, UserAddOutlined,
} from '@ant-design/icons';
import { refreshMenuAccess } from '../../app/menuAccess';
import { dateTime, errorText, number, t } from '../../i18n';
import { api } from '../../shared/api/client';
import {
  commitRoleBatch, listConsoleRoles, previewRoleBatch,
  type ConsoleRole, type DepartmentSelection, type RoleBatch, type RolePreview,
} from '../../shared/api/rolesConsole';
import { useAccess } from '../../shared/components/ui';
import { AuthSourceTags, useMemberAccounts, type Member, type MemberPage } from '../access-control/AccessControlPages';
import { RuleEvidence } from './RuleEvidence';
import './members-console.css';

export interface MembersConsoleProps {
  workspace: string;
  memberId?: string;
  filterRole?: string;
  batch?: DepartmentSelection;
  onMemberChange: (id?: string) => void;
  onResourceOpen: (id: string) => void;
  onRoleOpen: (id: string) => void;
  onHistory: (id: string) => void;
  onGuardChange?: (guard: (() => boolean) | null) => void;
}

interface Department { id: string; name: string; member_ids: string[]; namespace?: string }
interface Filters { query?: string; department?: string; role?: string; enabled?: boolean; assigned?: boolean }
interface Person extends Member { departments: Department[]; roles: ConsoleRole[] }
interface Directory { members: Person[]; roles: ConsoleRole[]; revision: number; departments: Department[]; userId: string }

const label = (role: ConsoleRole) => role.builtin ? t(`roleConsole.${role.code}`) : role.name;
const identity = (person: Member) => person.username || person.identities[0]?.subject || person.id;
const problem = (failure: unknown) => errorText(failure instanceof Error ? failure.message : t('加载失败'));
const departmentId = (node: Department) => [node.namespace, node.id].join('/');
const memberLabel = (person: Member) => [person.name, identity(person)].join(' · ');

async function roster(signal: AbortSignal) {
  const result = new Map<string, Member>();
  for (let page = 1; ; page++) {
    const { items, total } = await api<MemberPage>(`/members?page=${page}&page_size=100`, { signal });
    for (const member of items) result.set(member.id, member);
    if (page * 100 >= total || !items.length) return [...result.values()];
  }
}

function byMember<T extends { member_ids: string[] }>(items: T[]) {
  const map = new Map<string, T[]>();
  for (const item of items) for (const id of item.member_ids) {
    if (!map.has(id)) map.set(id, []);
    map.get(id)?.push(item);
  }
  return map;
}

async function directory(workspace: string, signal: AbortSignal): Promise<Directory> {
  const [people, rolesResponse, nodes, me] = await Promise.all([
    roster(signal), listConsoleRoles(workspace),
    api<{ items: Department[] }>('/authorization/directory/nodes', { signal, headers: { 'X-Workspace-ID': workspace } }),
    api<{ user_id: string }>('/me', { signal }),
  ]);
  const roles = rolesResponse.items.filter(role => !role.retired);
  const assignments = byMember(roles);
  const departments = byMember(nodes.items);
  return {
    roles, revision: rolesResponse.revision, departments: nodes.items, userId: me.user_id,
    members: people.map(member => ({
      ...member, roles: assignments.get(member.id) ?? [], departments: departments.get(member.id) ?? [],
    })),
  };
}

export interface AssignmentEditorProps extends Pick<MembersConsoleProps, 'workspace' | 'onGuardChange'> {
  data: Directory;
  ids: string[];
  remove?: string;
  department?: DepartmentSelection['department'];
  onClose: () => void;
  onSaved: () => void;
}

function AssignmentEditor({ workspace, data, ids, remove, department, onClose, onSaved, onGuardChange }: AssignmentEditorProps) {
  const [batch, setBatch] = useState<RoleBatch>({
    department_id: department?.id, member_ids: [...ids].sort(), revision: data.revision, add: [], remove: remove ? [remove] : [],
  });
  const [query, setQuery] = useState('');
  const [preview, setPreview] = useState<RolePreview>();
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    setExpired(false);
    if (!preview) return;
    const timer = window.setTimeout(() => setExpired(true), Math.max(0, preview.expires_at * 1000 - Date.now()));
    return () => window.clearTimeout(timer);
  }, [preview]);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [key, setKey] = useState('');
  const dirty = batch.add.length + batch.remove.length > 0;
  const loss = preview?.changes.some(item => item.lost.length > 0);
  const members = data.members.filter(person => ids.includes(person.id));
  const overlap = batch.add.length > 0 && members.some(member => {
    const selected = data.roles.filter(role => batch.add.includes(role.id) ||
      (role.member_ids.includes(member.id) && !batch.remove.includes(role.id)));
    const actions = selected.flatMap(role => role.actions);
    return actions.length > new Set(actions).size;
  });
  const source = department && data.departments.find(node => node.id === department.id && node.namespace === department.namespace);
  const stale = !!department && (!source || ids.some(id => !source.member_ids.includes(id)));
  const bootstrapRemoval = members.length === 1 && members[0].is_emergency && data.roles.some(
    role => role.code === 'admin' && role.member_ids.includes(members[0].id) && role.id === remove,
  );
  const invalid = members.length !== ids.length || members.some(person =>
    !person.enabled || (person.is_emergency && !bootstrapRemoval) || person.id === data.userId);

  useEffect(() => {
    if (!dirty) return;
    onGuardChange?.(() => {
      if (busy || !window.confirm(t('memberConsole.discard'))) return false;
      onClose();
      return true;
    });
    function unload(event: BeforeUnloadEvent) { event.preventDefault(); }
    window.addEventListener('beforeunload', unload);
    return () => {
      onGuardChange?.(null);
      window.removeEventListener('beforeunload', unload);
    };
  }, [busy, dirty, onGuardChange, onClose]);

  async function submit() {
    if (busy) return;
    if (preview && Date.now() >= preview.expires_at * 1000) {
      setExpired(true);
      return;
    }
    setBusy(true);
    setError('');
    try {
      if (!preview) {
        setKey(crypto.randomUUID());
        setPreview(await previewRoleBatch(workspace, batch));
      } else {
        await commitRoleBatch(workspace, batch, preview, confirmed, key);
        refreshMenuAccess();
        onSaved();
      }
    } catch (failure) {
      // Transport failures can occur after commit. Preserve the exact replay key and payload.
      const message = failure instanceof Error ? failure.message : '';
      setError(message.includes('STALE') ? t('governance.stale') : problem(failure));
      if (/^4\d\d/.test(message)) {
        setConfirmed(false);
        setPreview(undefined);
      }
    } finally {
      setBusy(false);
    }
  }

  return <Modal open width={640} title={preview ? t('memberConsole.preview') : t('memberConsole.assign')}
    onCancel={() => { if (!busy) onClose(); }} onOk={submit} confirmLoading={busy}
    okText={preview ? t('memberConsole.apply') : t('memberConsole.preview')}
    okButtonProps={{ disabled: (expired && !!preview) || stale || invalid || !dirty || (loss && !confirmed) }}>
    <div className="mc-editor">
      <strong>{t('workspaceAuthorization.workspaceName')} · {workspace}</strong>
      <div className="mc-review">{ids.map(id => {
        const person = members.find(item => item.id === id);
        return <Tag key={id}>{person ? memberLabel(person) : id}</Tag>;
      })}</div>
      {department && <small>{department.namespace} / {department.name} · {t('memberConsole.frozen')}</small>}
      {expired && preview && <Alert type="warning" showIcon title={t('governance.stale')} />}
      {stale && <Alert type="warning" showIcon title={t('memberConsole.stale')} />}
      {overlap && <Alert type="warning" showIcon title={t('memberConsole.overlap')} />}
      {invalid && <Alert type="warning" showIcon title={t('memberConsole.invalid')} />}
      {error && <Alert type="error" showIcon title={error} />}
      {!preview ? <>
        <Input allowClear prefix={<SearchOutlined />} value={query} onChange={e => setQuery(e.target.value)}
          aria-label={t('memberConsole.findRole')} placeholder={t('memberConsole.findRole')} />
        <div className="mc-picker">
          {data.roles.filter(role => label(role).toLowerCase().includes(query.trim().toLowerCase())).map(role => {
            const count = members.filter(item => role.member_ids.includes(item.id)).length;
            const added = batch.add.includes(role.id);
            const removed = batch.remove.includes(role.id);
            return <div key={role.id} className="mc-between">
              <Checkbox disabled={busy || !!bootstrapRemoval} checked={added || (!removed && count === ids.length)}
                indeterminate={!added && !removed && count > 0 && count < ids.length}
                onChange={event => {
                  const add = batch.add.filter(id => id !== role.id);
                  const remove = batch.remove.filter(id => id !== role.id);
                  if (event.target.checked && count < ids.length) add.push(role.id);
                  if (!event.target.checked && count > 0) remove.push(role.id);
                  setBatch({ ...batch, add: add.sort(), remove: remove.sort() });
                }}>{label(role)} <small>{t(role.builtin ? 'memberConsole.builtin' : 'memberConsole.custom')}</small></Checkbox>
              <Space>
                  <small>{t(role.scope_type === 'TENANT' ? 'memberConsole.tenant' : 'workspaceAuthorization.workspaceName')}</small>
                  {added && <Tag color="blue">{t('memberConsole.add')}</Tag>}
                  {removed && <Tag color="red">{t('memberConsole.remove')}</Tag>}
                  <small>{count} / {ids.length}</small>
                  {(added || removed) && <Button disabled={busy} size="small" type="link" onClick={() => setBatch({
                    ...batch, add: batch.add.filter(id => id !== role.id), remove: batch.remove.filter(id => id !== role.id),
                  })}>{t('重置')}</Button>}
              </Space>
            </div>;
          })}
        </div>
      </> : <>
        <div>{data.roles.filter(role => batch.add.includes(role.id) || batch.remove.includes(role.id)).map(role =>
          <Tag key={role.id}>{batch.add.includes(role.id) ? '+' : '−'} {label(role)} · {role.scope_type === 'TENANT' ? t('memberConsole.tenant') : workspace}</Tag>)}</div>
        {data.roles.some(r => r.scope_type === 'TENANT' && [...batch.add, ...batch.remove].includes(r.id)) &&
          <Alert showIcon type="warning" title={t('memberConsole.tenantChange')} />}
        <small>{t('governance.expires')} · {dateTime(new Date(preview.expires_at * 1000).toISOString())}</small>
        <div aria-live="polite" className="mc-picker">
          {preview.changes.map(change => {
            const person = members.find(item => item.id === change.member_id);
            return <div key={change.member_id}>
              <strong>{person ? memberLabel(person) : change.member_id}</strong>
              {change.winning_rules?.map(rule => {
                const subject = rule.subject_type === 'ROLE' && data.roles.find(r => r.id === rule.subject_id);
                return <RuleEvidence key={rule.id} workspace={workspace} subject={subject ? label(subject) : rule.subject_id}
                  target={rule.target} effect={rule.effect} ruleId={rule.id} />;
              })}
              {!!change.gained.length && <div><Tag color="blue">{t('memberConsole.gains')}</Tag>{change.gained.map(actionPreview).join(', ')}</div>}
              {!!change.lost.length && <div><Tag color="red">{t('memberConsole.losses')}</Tag>{change.lost.map(actionPreview).join(', ')}</div>}
              {!change.lost.length && !change.gained.length && <Tag>{t('memberConsole.unchanged')}</Tag>}
            </div>;
          })}
        </div>
        {loss && <Checkbox disabled={busy} checked={confirmed} onChange={e => setConfirmed(e.target.checked)}>{t('memberConsole.confirmLoss')}</Checkbox>}
        <Button disabled={busy} onClick={() => { setPreview(undefined); setConfirmed(false); }}>{t('编辑')}</Button>
      </>}
    </div>
  </Modal>;
}

function avatar(person: Person, size = 36) {
  return <Avatar className="mc-avatar" size={size}>{Array.from(person.name)[0]?.toUpperCase()}</Avatar>;
}

function status(person: Person) {
  return <span className={'mc-state ' + (!person.enabled ? 'disabled' : person.roles.length ? 'assigned' : 'pending')}>
    {person.enabled && !!person.roles.length && <CheckCircleOutlined />}
    {t(!person.enabled ? '已停用' : person.roles.length ? 'memberConsole.assigned' : 'memberConsole.pending')}
  </span>;
}

function departmentNames(person: Person) {
  return person.departments.map(node => node.name).join(' / ');
}

export function MembersConsole({ workspace, memberId, filterRole, batch, onMemberChange,
  onResourceOpen, onRoleOpen, onHistory, onGuardChange }: MembersConsoleProps) {
  const { admin } = useAccess();
  const { modal } = App.useApp();
  const [data, setData] = useState<Directory>();
  const [loading, setLoading] = useState(true);
  const [failure, setFailure] = useState('');
  const [reload, setReload] = useState(0);
  const refresh = () => setReload(value => value + 1);
  const accounts = useMemberAccounts(refresh, data?.userId);
  const [filters, setFilters] = useState<Filters>({ role: filterRole });
  const [filterOpen, setFilterOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(10);
  const [selection, setSelection] = useState<string[]>([]);
  const [editor, setEditor] = useState<Pick<AssignmentEditorProps, 'ids' | 'remove' | 'department'> | undefined>(batch);
  const [saved, setSaved] = useState<string>();
  const wrapper = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [detailsClosed, setDetailsClosed] = useState(false);
  const mobile = width < 880;
  const inline = width >= 1240;

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    if (wrapper.current) observer.observe(wrapper.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!admin) return;
    const controller = new AbortController();
    setLoading(true);
    setFailure('');
    void directory(workspace, controller.signal).then(result => {
      if (!controller.signal.aborted) setData(result);
    }).catch(error => {
      if (!controller.signal.aborted) { setData(undefined); setFailure(problem(error)); }
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [admin, workspace, reload]);

  const closeDetails = () => {
    setDetailsClosed(true);
    if (memberId) onMemberChange();
  };
  useEffect(() => {
    if (!inline || editor) return;
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector('.ant-modal-wrap:not([style*="display: none"]),.ant-drawer-open')) {
        closeDetails();
      }
    }
    document.addEventListener('keydown', escape);
    return () => document.removeEventListener('keydown', escape);
  }, [memberId, inline, editor, onMemberChange]);

  const matches = useMemo(() => {
    const query = filters.query?.trim().toLowerCase();
    return data?.members.filter(person =>
      (!query || [person.id, person.name, person.username, ...person.identities.map(item => item.subject)]
        .some(field => field?.toLowerCase().includes(query))) &&
      (!filters.department || person.departments.some(node => departmentId(node) === filters.department)) &&
      (!filters.role || person.roles.some(role => role.id === filters.role)) &&
      (filters.enabled === undefined || filters.enabled === person.enabled) &&
      (filters.assigned === undefined || filters.assigned === !!person.roles.length)) ?? [];
  }, [data, filters]);

  useEffect(() => {
    if (!memberId) return;
    const index = matches.findIndex(item => item.id === memberId);
    if (index >= 0) setPage(Math.floor(index / size) + 1);
  }, [matches, memberId, size]);

  if (!admin) return <Alert type="warning" showIcon title={t('仅管理员可管理成员')} />;

  const currentPage = Math.min(page, Math.ceil(matches.length / size) || 1);
  const rows = matches.slice((currentPage - 1) * size, currentPage * size);
  const checked = rows.filter(person => selection.includes(person.id)).length;
  const activeId = memberId ?? (inline && !detailsClosed && !batch ? rows[0]?.id : undefined);
  const person = data?.members.find(item => item.id === activeId);
  const actions = new Set(person?.roles.flatMap(role => role.actions));
  const rules = person?.roles.flatMap(role => role.rules.map(rule => ({ role, rule }))) ?? [];
  const activeRules = new Set(rules.filter(({ rule }) => rule.state === 'ACTIVE').map(({ rule }) => rule.id));
  const savedPerson = data?.members.find(item => item.id === saved);
  const hasActivity = !mobile && matches.some(item => item.last_active_at);
  const activeFilters = Object.values(filters).filter(value => value !== undefined && value !== '').length;
  const change = (values: Filters) => {
    function apply() {
      setSelection([]);
      setFilters(values);
      setPage(1);
    }
    if (!selection.length) apply();
    else modal.confirm({ title: t('memberConsole.clear'), onOk: apply });
  };
  const filterControls = <div className="mc-filters">
    <Input allowClear prefix={<SearchOutlined />} aria-label={t('搜索姓名、用户名、身份或 ID')} placeholder={t('搜索姓名、用户名、身份或 ID')}
      value={filters.query ?? ''} onChange={e => change({ ...filters, query: e.target.value })} />
    <Select allowClear showSearch optionFilterProp="label" placeholder={t('memberConsole.department')}
      aria-label={t('memberConsole.department')} value={filters.department}
      onChange={department => change({ ...filters, department })}
      options={data?.departments.map(node => ({
        value: departmentId(node),
        label: node.name + ' · ' + t(node.namespace === 'local' ? 'memberConsole.local' : 'memberConsole.synced'),
      }))} />
    <Select allowClear showSearch optionFilterProp="label" placeholder={t('全部角色')} aria-label={t('全部角色')}
      value={filters.role} onChange={role => change({ ...filters, role })}
      options={data?.roles.map(role => ({ value: role.id, label: label(role) }))} />
    <Select allowClear placeholder={t('memberConsole.account')} aria-label={t('memberConsole.account')}
      value={filters.enabled === undefined ? undefined : Number(filters.enabled)}
      onChange={value => change({ ...filters, enabled: value === undefined ? undefined : !!value })}
      options={[{ value: 1, label: t('已启用') }, { value: 0, label: t('已停用') }]} />
    <Select allowClear placeholder={t('memberConsole.assignment')} aria-label={t('memberConsole.assignment')}
      value={filters.assigned === undefined ? undefined : Number(filters.assigned)}
      onChange={value => change({ ...filters, assigned: value === undefined ? undefined : !!value })}
      options={[{ value: 1, label: t('memberConsole.assigned') }, { value: 0, label: t('memberConsole.pending') }]} />
    <Button type="link" onClick={() => change({})}>{t('重置')}</Button>
  </div>;

  function menu(member: Person) {
    return <Dropdown trigger={['click']} menu={{ items: [
      ...accounts.actions(member),
      { key: 'history', label: t('memberConsole.history'), onClick: () => onHistory(member.id) },
    ] }}><Button type="text" size="small" icon={<EllipsisOutlined />} aria-label={t('操作')} /></Dropdown>;
  }

  const details = person ? <div className="mc-details" key={person.id}>
    <div className="mc-profile">
      {avatar(person, 62)}
      <div>
        <Space wrap><h2>{person.name}</h2>{status(person)}</Space>
        <p>{identity(person)}</p>
        {!!person.departments.length && <small><ApartmentOutlined /> {departmentNames(person)}</small>}
      </div>
      {menu(person)}
      {inline && <Button type="text" icon={<CloseOutlined />} aria-label={t('memberConsole.close')} onClick={closeDetails} />}
    </div>
    <Tabs tabBarGutter={18} items={[
      { key: 'roles', label: t('memberConsole.roles'), children: <>
        <div className="mc-between">
          <h3>{t('memberConsole.assignments')}</h3>
          <Button type="link" icon={<PlusOutlined />} onClick={() => setEditor({ ids: [person.id] })}>
            {t('memberConsole.assign')}
          </Button>
        </div>
        {!person.roles.length && <p>{t('memberConsole.pending')}</p>}
        {person.roles.map(role => <div className="mc-card" key={role.id}>
          {role.builtin ? <TeamOutlined /> : <CrownOutlined />}
          <div>
            <button className="mc-link" onClick={() => onRoleOpen(role.id)}>{label(role)}</button>
            <Tag color={role.builtin ? 'default' : 'blue'}>{t(role.builtin ? 'memberConsole.builtin' : 'memberConsole.custom')}</Tag>
            <small>{role.scope_type === 'TENANT' ? t('memberConsole.tenant') : workspace} · {t('memberConsole.actions')} · {number(role.actions.length)}　{t('roleConsole.resources')} · {number(role.rules.filter(rule => rule.state === 'ACTIVE').length)}</small>
          </div>
          <Button type="text" size="small" icon={<EditOutlined />} aria-label={t('编辑')} disabled={!person.enabled || person.is_emergency || person.id === data?.userId}
            onClick={() => setEditor({ ids: [person.id] })} />
          {person.enabled && (!person.is_emergency || role.code === 'admin') && person.id !== data?.userId && <Button type="text" size="small" icon={<DeleteOutlined />} aria-label={t('memberConsole.remove')}
            onClick={() => setEditor({ ids: [person.id], remove: role.id })} />}
        </div>)}
        <h3>{t('memberConsole.summary')}</h3>
        <div className="mc-summary">
          <div><AppstoreOutlined /> {t('memberConsole.actions')}<b>{number(actions.size)}</b></div>
          <div><SafetyCertificateOutlined /> {t('roleConsole.resources')}<b>{number(activeRules.size)}</b></div>
          <div><DatabaseOutlined /> {t('memberConsole.department')}<b>{number(person.departments.length)}</b></div>
        </div>
        <h3>{t('memberConsole.account')}</h3>
        <Space wrap><AuthSourceTags member={person} />
          <Tag>{t(person.enabled ? '已启用' : '已停用')}</Tag>
          {person.is_emergency && <Tag>{t('应急管理员')}</Tag>}
        </Space>
        {person.last_active_at && <p>{t('最近活动')} · {dateTime(person.last_active_at)}</p>}
      </> },
      { key: 'resources', label: t('memberConsole.resources'), children: <>
        <p>{t('memberConsole.verifyInfo')}</p>
        {!rules.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t('workspaceAuthorization.noRules')} />}
        {rules.map(({ role, rule }) => <div className="mc-card" key={rule.id}>
          <div>
            <button className="mc-link" onClick={() => onRoleOpen(role.id)}>{label(role)}</button>
            <Tag>{t('workspaceAuthorization.' + rule.state)}</Tag>
            <RuleEvidence workspace={workspace} subject={label(role)} ruleId={rule.id} effect={rule.effect}
              target={[rule.resource_type, rule.resource_id, rule.resource_version, rule.action].filter(Boolean).join(' / ')} />
            {rule.effective_at && <small>{t('workspaceAuthorization.effectiveAt')} · {dateTime(rule.effective_at)}</small>}
            {rule.expires_at && <small>{t('workspaceAuthorization.expiry')} · {dateTime(rule.expires_at)}</small>}
          </div>
        </div>)}
      </> },
      { key: 'scope', label: t('memberConsole.scope'), children: <>
        <h3>{t('workspaceAuthorization.workspaceName')} · {workspace}</h3>
        <p>{t('memberConsole.scopeInfo')}</p>
        {person.roles.map(role => <p key={role.id}>{label(role)} · {t(role.scope_type === 'TENANT' ? 'memberConsole.tenant' : 'workspaceAuthorization.workspaceName')}</p>)}
      </> },
      { key: 'history', label: t('memberConsole.history'), children:
        <Button icon={<HistoryOutlined />} onClick={() => onHistory(person.id)}>{t('memberConsole.viewHistory')}</Button> },
    ]} />
    <Button block type="primary" icon={<SafetyCertificateOutlined />} onClick={() => onResourceOpen(person.id)}>
      {t('memberConsole.verify')}
    </Button>
  </div> : <div className="mc-details">
    {inline && <Button onClick={closeDetails}>{t('memberConsole.close')}</Button>}
    {loading ? <Spin /> : <Empty description={failure || t('暂无成员')} />}
  </div>;

  return <div ref={wrapper} className="mc-layout">
    <section className="mc-list">
      {accounts.dialogs}
      {failure && <Alert type="error" showIcon title={failure} action={<Button onClick={refresh}>{t('刷新')}</Button>} />}
      {savedPerson && <Alert closable onClose={() => setSaved(undefined)} type="success" showIcon title={t('已保存')}
        action={<Space wrap>
          <Button onClick={() => onResourceOpen(savedPerson.id)}>{t('memberConsole.verify')}</Button>
          <Button onClick={() => onHistory(savedPerson.id)}>{t('memberConsole.viewHistory')}</Button>
        </Space>} />}
      <div className="mc-between">
        <h2>{t('memberConsole.title')} <small aria-live="polite">({number(data?.members.length ?? 0)})</small></h2>
        <Space wrap>
          <Button icon={<ReloadOutlined />} aria-label={t('刷新')} onClick={refresh} loading={loading} />
          <Button icon={<TeamOutlined />} disabled={!selection.length || loading} onClick={() => setEditor({ ids: selection })}>
            {t('memberConsole.batch')}
          </Button>
          <Button type="primary" icon={<UserAddOutlined />} onClick={accounts.invite}>{t('新增成员')}</Button>
        </Space>
      </div>
      {mobile ? <>
        <Button icon={<FilterOutlined />} onClick={() => setFilterOpen(true)}>{t('memberConsole.filter')} ({activeFilters})</Button>
        <Drawer title={t('memberConsole.filter')} open={filterOpen} onClose={() => setFilterOpen(false)}>{filterControls}</Drawer>
      </> : filterControls}
      {selection.length > 0 && <div className="mc-between">
        <span aria-live="polite">{t('memberConsole.selected')} · {number(selection.length)}</span>
        <div className="mc-review">{selection.map(id => <Tag key={id} closable onClose={() => setSelection(selection.filter(key => key !== id))}>
          {data?.members.find(item => item.id === id)?.name ?? id}
        </Tag>)}</div>
        <Button type="link" onClick={() => setSelection([])}>{t('重置')}</Button>
      </div>}
      <Spin spinning={loading}>
        <div className="mc-grid">
          <table>
            <thead><tr>
              <th><Checkbox checked={!!rows.length && checked === rows.length} indeterminate={!!checked && checked < rows.length}
                aria-label={t('memberConsole.selectPage')} disabled={!rows.length}
                onChange={event => setSelection(event.target.checked ? [...new Set([...selection, ...rows.map(item => item.id)])]
                  : selection.filter(id => !rows.some(item => item.id === id)))} /></th>
              <th>{t('成员')}</th>
              {!mobile && <><th>{t('memberConsole.department')}</th><th>{t('角色')}</th></>}
              <th>{t('状态')}</th>
              {hasActivity && <th>{t('最近活动')}</th>}
              <th>{t('操作')}</th>
            </tr></thead>
            <tbody>{rows.map(row => <tr key={row.id} aria-selected={row.id === activeId}
              onClick={event => { if (!(event.target as Element).closest('button,label,input,.ant-dropdown')) onMemberChange(row.id); }}>
              <td><Checkbox aria-label={memberLabel(row)} checked={selection.includes(row.id)}
                onChange={event => setSelection(event.target.checked ? [...selection, row.id] : selection.filter(id => id !== row.id))} /></td>
              <td><button className="mc-name mc-link" onClick={() => onMemberChange(row.id)}>
                {avatar(row)}
                <span>{row.name}<small>{identity(row)}</small></span>
                {row.id === activeId && <CheckOutlined />}
              </button></td>
              {!mobile && <>
                <td>{row.departments.length ? <span className="mc-dept" title={departmentNames(row)}><TeamOutlined /> {departmentNames(row)}</span> : '—'}</td>
                <td><div className="mc-chips">{row.roles.slice(0, 2).map(role =>
                  <Tag key={role.id} closable={row.enabled && !row.is_emergency && row.id !== data?.userId} onClose={event => {
                    event.preventDefault(); event.stopPropagation(); setEditor({ ids: [row.id], remove: role.id });
                  }}><button className="mc-link" title={label(role)} onClick={() => onRoleOpen(role.id)}>{label(role)}</button></Tag>)}
                  {row.roles.length > 2 && <button className="mc-link" onClick={() => onMemberChange(row.id)}>+{row.roles.length - 2}</button>}
                </div></td>
              </>}
              <td>{status(row)}</td>
              {hasActivity && <td><small>{row.last_active_at && dateTime(row.last_active_at)}</small></td>}
              <td><Space size={0}>
                <Button size="small" type="text" aria-label={t('workspaceAuthorization.manageMember')} icon={<EditOutlined />}
                  onClick={() => onMemberChange(row.id)} />{menu(row)}
              </Space></td>
            </tr>)}</tbody>
          </table>
          {!loading && !rows.length && !failure && <Empty description={t('暂无成员')} />}
        </div>
      </Spin>
      <Pagination total={matches.length} current={currentPage} pageSize={size} showSizeChanger responsive
        showTotal={total => t('共 {{v0}} 条', { v0: total })} pageSizeOptions={[10,20,50]}
        onChange={(next, length) => { setPage(size === length ? next : 1); setSize(length); }} />
    </section>
    {inline && activeId && <aside>{details}</aside>}
    {!inline && <Drawer open={!!memberId} size={mobile ? '100%' : 420} destroyOnHidden
      onClose={() => onMemberChange()} title={t('workspaceAuthorization.manageMember')} styles={{ body: {padding: 0} }}>{details}</Drawer>}
    {editor && data && <AssignmentEditor {...editor} workspace={workspace} data={data} onGuardChange={onGuardChange}
      onClose={() => setEditor(undefined)} onSaved={() => {
        setSaved(editor.ids[0]); setSelection([]); setEditor(undefined); refresh();
      }} />}
  </div>;
}
