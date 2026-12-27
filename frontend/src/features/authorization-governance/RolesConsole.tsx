import { actionLabel, actionPreview } from './actionLabel';
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Avatar,
  Button,
  Checkbox,
  Descriptions,
  Drawer,
  Empty,
  Input,
  Modal,
  Select,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
} from 'antd';
import {
  AppstoreOutlined,
  ArrowLeftOutlined,
  BookOutlined,
  CheckOutlined,
  CrownFilled,
  TeamOutlined,
  DownOutlined,
  EyeOutlined,
  FolderOutlined,
  InfoCircleOutlined,
  LockOutlined,
  PlusOutlined,
  RightOutlined,
  SearchOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { useTranslation } from 'react-i18next';
import {
  createConsoleRole,
  listConsoleRoles,
  saveRoleActions,
  type ConsoleRole,
} from '../../shared/api/rolesConsole';
import { workspaceAuthorization } from '../../shared/api/workspaceAuthorization';
import { ErrorAlert, useMutation, useRequest } from './workspaceRuleControls';
import { RoleResources } from './WorkspaceAuthorization';
import { RuleEvidence } from './RuleEvidence';
import './roles-console.css';

export interface RolesConsoleProps {
  workspace: string;
  roleId?: string;
  onRoleChange: (id: string) => void;
  onMemberOpen: (id: string) => void;
  onMembers: (role: string) => void;
  onGuardChange?: (guard: (() => boolean) | null) => void;
}

function icon(role: ConsoleRole) {
  if (!role.builtin) return <BookOutlined />;
  return role.code === 'admin' ? <CrownFilled /> : role.code === 'viewer' ? <EyeOutlined /> : <UserOutlined />;
}

export function RolesConsole({
  workspace,
  roleId,
  onRoleChange,
  onMemberOpen,
  onMembers,
  onGuardChange,
}: RolesConsoleProps) {
  const { t, i18n } = useTranslation();
  const l = (key: string) => t('roleConsole.' + key);
  const w = (key: string) => t('workspaceAuthorization.' + key);
  const title = (r: ConsoleRole) => (r.builtin && r.code ? l(r.code) : r.name);
  const origin = (r: ConsoleRole) => l(r.builtin ? 'builtin' : 'custom');
  const directory = useRequest(useCallback(() => listConsoleRoles(workspace), [workspace]));
  const mutation = useMutation();
  const [search, setSearch] = useState('');
  const [facet, setFacet] = useState('all');
  const [tab, setTab] = useState('functions');
  const [showDetails, setShowDetails] = useState(false);
  const [showIndex, setShowIndex] = useState(!roleId);
  const [draft, setDraft] = useState<string[]>();
  const [collapsed, setCollapsed] = useState<string[]>([]);
  const [selected, setSelected] = useState(false);
  const [query, setQuery] = useState('');
  const [ruleQuery, setRuleQuery] = useState('');
  const [status, setStatus] = useState<string>();
  const [mode, setMode] = useState<'create' | 'rename' | 'retire' | 'preview'>();
  const [name, setName] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const dirty = !!draft || !!mode;
  useEffect(() => {
    setTab('functions');
    setSelected(false);
    setQuery('');
    setCollapsed([]);
    setRuleQuery('');
    setStatus(undefined);
    setShowIndex(!roleId);
  }, [roleId]);
  useEffect(() => {
    if (!dirty) return;
    const leave = () => {
      if (mutation.busy || !window.confirm(t('roleConsole.discard'))) return false;
      setDraft(undefined);
      setMode(undefined);
      return true;
    };
    onGuardChange?.(leave);
    const unload = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', unload);
    return () => {
      onGuardChange?.(null);
      window.removeEventListener('beforeunload', unload);
    };
  }, [dirty, mutation.busy, onGuardChange, t]);
  // Keep the active resource editor mounted while its role counters refresh.
  const data = directory.data ?? (tab === 'resources' ? directory.previous : undefined);
  if (!data)
    return directory.loading ? (
      <Spin />
    ) : (
      <Space>
        <ErrorAlert failed />
        <Button onClick={directory.refresh}>{w('retryRules')}</Button>
      </Space>
    );
  const active = data.items.filter((r) => !r.retired);
  const facets = {
    all: active,
    builtin: active.filter((r) => r.builtin),
    custom: active.filter((r) => !r.builtin),
    retired: data.items.filter((r) => r.retired),
  };
  const visible = (facets[facet as keyof typeof facets] ?? []).filter((r) =>
    title(r).toLowerCase().includes(search.trim().toLowerCase()),
  );
  const role = roleId ? data.items.find((r) => r.id === roleId) : active[0];
  const index = (
    <section className="rc-index">
      <div className="rc-heading">
        <h3 aria-live="polite">
          {l('list')} <small>({active.length})</small>
        </h3>
        <Button
          type="primary"
          disabled={dirty || !role}
          icon={<PlusOutlined />}
          onClick={() => {
            setName('');
            setMode('create');
          }}
        >
          {l('create')}
        </Button>
      </div>
      <Input
        allowClear
        prefix={<SearchOutlined />}
        placeholder={l('search')}
        aria-label={l('search')}
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <div className="rc-facets">
        {Object.entries(facets).map(([key, items]) =>
          key === 'retired' && !items.length ? null : (
            <button key={key} aria-pressed={key === facet} onClick={() => setFacet(key)}>
              {key === 'retired' ? w(key) : l(key)} {items.length}
            </button>
          ),
        )}
      </div>
      {visible.map((r) => (
        <button
          key={r.id}
          className="rc-row"
          aria-pressed={r.id === role?.id}
          onClick={() => {
            if (r.id !== role?.id) onRoleChange(r.id);
            setShowIndex(false);
          }}
        >
          <span className={'rc-icon ' + (r.builtin ? r.code : '')}>{icon(r)}</span>
          <span>
            <strong>{title(r)}</strong> <small>{origin(r)}</small>
            <em>
              {r.scope_type === 'TENANT' ? l('tenant') : workspace} · {l('members')} {r.member_ids.length}
            </em>
          </span>
          {r.id === role?.id && <CheckOutlined />}
        </button>
      ))}
      {!visible.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
    </section>
  );
  if (!role)
    return (
      <div className="rc-layout">
        {index}
        <Alert type="warning" title={w('linkedRoleUnavailable')} />
      </div>
    );
  const missing = !role.builtin && role.actions.some(code => !data.editable_actions.includes(code));
  const editable = !role.is_protected && !role.builtin && !role.retired && !missing;
  const codes = draft ?? role.actions;
  const catalog = [...new Set([
    ...(data.action_codes ?? data.items.filter(item => item.builtin).flatMap(item => item.actions)),
    ...data.editable_actions,
    ...role.actions,
  ])];
  // Keep granted modules visible first without reordering rows as the draft changes.
  const grantedModules = new Set(role.actions.map(code => code.split('.')[0]));
  const modules = [...new Set(catalog.map(code => code.split('.')[0]))]
    .sort((a, b) => Number(grantedModules.has(b)) - Number(grantedModules.has(a)));
  const description = (code: string) => {
    const [module, action, nested] = code.split('.');
    if (nested || code === 'approval.submit') return actionLabel(code);
    if (!i18n.exists('roleConsole.' + action) || !i18n.exists('roleConsole.' + module)) return code;
    if (action === 'self') return l(action);
    const separator = i18n.language.startsWith('zh') ? '' : ' ';
    return i18n.language === 'hi' ? l(module) + separator + l(action) : l(action) + separator + l(module);
  };
  const change = (items: string[], checked: boolean) =>
    setDraft(checked ? [...new Set([...codes, ...items])] : codes.filter((code) => !items.includes(code)));
  const lost = role.actions.filter((code) => !codes.includes(code));
  const gained = codes.filter((code) => !role.actions.includes(code));
  const members = data.members.filter((m) => role.member_ids.includes(m.id));
  const count = (effect: string) =>
    role.retired ? 0 : role.rules.filter((rule) => rule.state === 'ACTIVE' && rule.effect === effect).length;
  const summary = (
    <>
      <h3>{l('summary')}</h3>
      <div className="rc-subject">
        <span className="rc-icon">{icon(role)}</span>
        <strong>{title(role)}</strong>
      </div>
      <div className="rc-heading">
        {l('origin')}
        <strong>{origin(role)}</strong>
      </div>
      <div className="rc-heading">
        {l('scope')}
        <strong>{role.scope_type === 'TENANT' ? l('tenant') : workspace}</strong>
      </div>
      <div className="rc-heading">
        {l('revision')}
        <strong>{data.revision}</strong>
      </div>
      <hr />
      <h3>{l('stats')}</h3>
      <div className="rc-stats">
        <div>
          <b>{role.retired ? 0 : role.actions.length}</b>
          {l('functions')}
        </div>
        <div>
          <b>{count('ALLOW')}</b>
          {w('ALLOW')}
        </div>
        <div>
          <b>{count('DENY')}</b>
          {w('DENY')}
        </div>
      </div>
      <hr />
      <div className="rc-heading">
        <h3>
          {l('members')} <small>({members.length})</small>
        </h3>
        {!role.retired && (
          <Button type="link" size="small" onClick={() => onMembers(role.id)}>
            {l('view')} <RightOutlined />
          </Button>
        )}
      </div>
      {members.slice(0, 6).map((m) => (
        <button className="rc-row" key={m.id} onClick={() => onMemberOpen(m.id)}>
          <Avatar>{m.name.slice(0, 1)}</Avatar>
          <strong>{m.name}</strong>
          <RightOutlined />
        </button>
      ))}
      {!members.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
    </>
  );
  const inherited = role.actions.filter(code => data.action_registry?.[code]?.inheritable);
  const filters = query.trim().toLowerCase();
  const filtered = catalog.filter(
    (code) =>
      (!selected || codes.includes(code)) && (code + ' ' + description(code) + ' ' + actionLabel(code)).toLowerCase().includes(filters),
  );
  const rules = role.rules.filter(
    (r) =>
      (!status || r.state === status) &&
      [r.resource_type, r.resource_id, r.resource_version, r.action]
        .join(' ')
        .toLowerCase()
        .includes(ruleQuery.trim().toLowerCase()),
  );
  const date = (time: string) => new Date(time).toLocaleString(i18n.language);
  const client = workspaceAuthorization(workspace);
  const needsConfirmation = mode === 'retire' || (mode === 'preview' && lost.length > 0);
  const needsName = mode === 'create' || mode === 'rename';
  function submit() {
    if (!role || !data) return;
    let created = '';
    void mutation.run(
      async () => {
        if (mode === 'create') created = (await createConsoleRole(workspace, name.trim())).id;
        if (mode === 'rename') await client.renameRole(role.id, name.trim(), data.revision);
        if (mode === 'retire') await client.retireRole(role.id, data.revision);
        if (mode === 'preview') await saveRoleActions(workspace, role.id, data.revision, codes, confirmed);
      },
      () => {
        setMode(undefined);
        setDraft(undefined);
        directory.refresh();
        if (created) {
          setFacet('all');
          setSearch('');
          setShowIndex(false);
          setTab('functions');
          onGuardChange?.(null);
          onRoleChange(created);
        }
        if (mode === 'retire') setFacet('retired');
      },
    );
  }
  return (
    <div className="rc-container">
      <div className={'rc-layout ' + (showIndex ? 'rc-show-index' : 'rc-show-main')}>
        {index}
        <section className="rc-main">
          <div className="rc-heading">
            <Button
              className="rc-back"
              icon={<ArrowLeftOutlined />}
              aria-label={l('list')}
              onClick={() => setShowIndex(true)}
            />
            <div className="rc-subject">
              <span className="rc-icon">{icon(role)}</span>
              <div>
                <h2>
                  {title(role)} <Tag color="blue">{role.retired ? w('retired') : origin(role)}</Tag>
                </h2>
                <small>
                  {role.builtin ? (
                    <>
                      <LockOutlined /> {l('locked')}
                    </>
                  ) : (
                    l('shared')
                  )}
                </small>
              </div>
            </div>
            <Space wrap>
              <Button className="rc-more" onClick={() => setShowDetails(true)}>
                {l('details')}
              </Button>
              {editable && !draft && tab === 'functions' && (
                <Button type="primary" onClick={() => setDraft(role.actions)}>
                  {l('edit')}
                </Button>
              )}
            </Space>
          </div>
          <Tabs
            className="rc-tabs"
            activeKey={tab}
            onChange={setTab}
            items={[
              { key: 'functions', label: l('functions'), icon: <AppstoreOutlined /> },
              { key: 'resources', label: l('resources'), icon: <FolderOutlined /> },
              { key: 'members', label: l('members'), icon: <TeamOutlined /> },
              { key: 'info', label: l('info'), icon: <InfoCircleOutlined /> },
            ]}
          />
          {missing && <Alert showIcon type="warning" title={l('incomplete')} />}
          {tab === 'functions' && (
            <>
              <div className="rc-heading">
                <h3>{l('config')}</h3>
                <Space wrap>
                  <Checkbox checked={selected} onChange={(e) => setSelected(e.target.checked)}>
                    {l('selected')}
                  </Checkbox>
                  <Button onClick={() => setCollapsed(collapsed.length ? [] : modules)}>
                    {l(collapsed.length ? 'expand' : 'collapse')}
                  </Button>
                </Space>
              </div>
              <Input
                allowClear
                prefix={<SearchOutlined />}
                placeholder={l('actions')}
                aria-label={l('actions')}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <div className="rc-actions">
                <div className="rc-column">
                  <strong>{l('module')}</strong>
                  <strong>{l('description')}</strong>
                </div>
                {modules.map((module) => {
                  const all = catalog.filter((code) => code.startsWith(module + '.'));
                  const eligible = all.filter(code => data.editable_actions.includes(code));
                  const assigned = eligible.filter(code => codes.includes(code)).length;
                  const items = all.filter((code) => filtered.includes(code));
                  const n = all.filter((code) => codes.includes(code)).length;
                  if (!items.length) return null;
                  const hidden = collapsed.includes(module);
                  return (
                    <div key={module}>
                      <div className="rc-group">
                        <button
                          aria-expanded={!hidden}
                          onClick={() =>
                            setCollapsed(hidden ? collapsed.filter((m) => m !== module) : [...collapsed, module])
                          }
                        >
                          {hidden ? <RightOutlined /> : <DownOutlined />} <FolderOutlined /> {t('roleConsole.' + module, {defaultValue:module})} ({n}/
                          {all.length}){draft && eligible.length !== all.length && ' · ' + t('roleConsole.eligible {{count}}', {count:eligible.length})}
                        </button>
                        {draft && eligible.length > 0 && (
                          <Checkbox
                            aria-label={l(module)}
                            checked={assigned === eligible.length}
                            indeterminate={assigned > 0 && assigned < eligible.length}
                            disabled={selected || !!filters}
                            onChange={(e) => change(eligible, e.target.checked)}
                          />
                        )}
                      </div>
                      {!hidden &&
                        items.map((code) => (
                          <div className="rc-column" key={code}>
                            <Checkbox
                              checked={codes.includes(code)}
                              disabled={!draft || !eligible.includes(code)}
                              onChange={(e) => change([code], e.target.checked)}
                            >
                              {description(code)}
                            </Checkbox>
                            <span title={code}>
                              {description(code) === actionLabel(code) ? code : actionLabel(code)}
                              {data.action_registry?.[code] && <small className="rc-attributes">
                                {t(data.action_registry[code].scope === 'TENANT' ? 'memberConsole.tenant' : 'workspaceAuthorization.workspaceName')}
                                {data.action_registry[code].inheritable && ' · ' + l('inherited')}
                                {data.action_registry[code].delegable && ' · ' + l('delegable')}
                              </small>}
                            </span>
                          </div>
                        ))}
                    </div>
                  );
                })}
                {!filtered.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </div>
            </>
          )}
          {tab === 'resources' && !role.retired && (
            <RoleResources key={role.id} role={role} workspace={workspace} onChanged={directory.refresh} />
          )}
          {tab === 'resources' && role.retired && (
            <>
              <div className="rc-heading">
                <Input
                  allowClear
                  placeholder={w('ruleTarget')}
                  aria-label={w('ruleTarget')}
                  value={ruleQuery}
                  onChange={(e) => setRuleQuery(e.target.value)}
                />
                <Select
                  allowClear
                  aria-label={w('ruleStatusFilter')}
                  placeholder={w('ruleStatusFilter')}
                  value={status}
                  onChange={setStatus}
                  options={['ACTIVE', 'EXPIRED', 'REVOKED', 'DISABLED', 'SCHEDULED'].map((value) => ({
                    value,
                    label: w(value),
                  }))}
                />
              </div>
              {rules.map((rule) => (
                <div className="rc-rule" key={rule.id}>
                  <RuleEvidence workspace={workspace} subject={title(role)} ruleId={rule.id} effect={rule.effect}
                    target={[rule.resource_type, rule.resource_id, rule.resource_version, rule.action].filter(Boolean).join(' / ')} />
                  <p>
                    {w(rule.state)} · {rule.effective_at && date(rule.effective_at)} –{' '}
                    {rule.expires_at ? date(rule.expires_at) : w('noExpiry')}
                  </p>

                </div>
              ))}
              {!rules.length && <Empty description={w('noMatchingRules')} />}
            </>
          )}
          {tab === 'members' && (
            <>
              <div className="rc-heading">
                <h3>{l('members')} ({members.length})</h3>
                {!role.retired && <Button onClick={() => onMembers(role.id)}>{w('manageMember')}</Button>}
              </div>
              <Table rowKey="id" size="small" dataSource={members}
                pagination={{ pageSize: 10, hideOnSinglePage: true, showSizeChanger: false }}
                columns={[
                  { title: w('member'), render: (_, member) => (
                    <Button type="link" onClick={() => onMemberOpen(member.id)}>
                      <Avatar size="small">{member.name.slice(0, 1)}</Avatar>{member.name}
                    </Button>
                  ) },
                  { title: w('ruleSubjectId'), dataIndex: 'id' },
                ]} />
            </>
          )}
          {tab === 'info' && (
            <>
              <Descriptions
                column={1}
                bordered
                items={[
                  { label: w('roleName'), children: title(role) },
                  { label: l('code'), children: role.code || role.id },
                  { label: l('scope'), children: role.scope_type === 'TENANT' ? l('tenant') : l('local') },
                  { label: w('workspaceName'), children: workspace },
                  { label: l('inherited'), children: inherited.map(code => actionLabel(code)).join(' · ') || '—' },
                  { label: t('状态'), children: role.retired ? w('retired') : w('ACTIVE') },
                  { label: l('origin'), children: origin(role) },
                  { label: l('revision'), children: data.revision },
                ]}
              />
              {editable && (
                <Space style={{ marginTop: 16 }}>
                  <Button
                    disabled={!!draft}
                    onClick={() => {
                      setName(role.name);
                      setMode('rename');
                    }}
                  >
                    {w('rename')}
                  </Button>
                  <Button
                    disabled={!!draft}
                    danger
                    onClick={() => {
                      setConfirmed(false);
                      setMode('retire');
                    }}
                  >
                    {w('retire')}
                  </Button>
                </Space>
              )}
            </>
          )}
          {draft && (
            <div className="rc-footer">
              <Button onClick={() => setDraft(undefined)}>{l('cancel')}</Button>
              <Button
                type="primary"
                disabled={!lost.length && !gained.length}
                onClick={() => {
                  setConfirmed(false);
                  setMode('preview');
                }}
              >
                {l('preview')}
              </Button>
            </div>
          )}
        </section>
        <section className="rc-summary">{summary}</section>
      </div>
      <Drawer size={360} open={showDetails} onClose={() => setShowDetails(false)}>
        {summary}
      </Drawer>
      <Modal
        open={!!mode}
        title={mode === 'create' || mode === 'preview' ? l(mode) : mode ? w(mode) : ''}
        onCancel={() => { if (!mutation.busy) { mutation.clear(); setMode(undefined); } }}
        confirmLoading={mutation.busy}
        onOk={submit}
        okText={mode === 'create' ? l('create') : l('confirm')}
        okButtonProps={{
          danger: mode === 'retire',
          disabled: mutation.error.includes('STALE') || (needsConfirmation && !confirmed) || (needsName && !name.trim()),
        }}
      >
        {mutation.error.includes('STALE') ?
          <Alert type="error" title={t('governance.stale')} action={<Button onClick={() => {
            setDraft(undefined);
            setMode(undefined);
            mutation.clear();
            directory.refresh();
          }}>{t('刷新')}</Button>} /> : <ErrorAlert error={mutation.error} />}
        <Alert type={mode === 'retire' ? 'warning' : 'info'} showIcon
          title={mode === 'preview' ? l('local') : l('shared')} />
        <p>{workspace} {mode !== 'create' && ' · ' + title(role)}</p>
        {(mode === 'retire' || mode === 'rename') && role.affected_workspaces?.map(scope =>
          <div className="rc-impact" key={scope.business_id + '/' + scope.workspace_id}>
            <strong>{scope.business_id} / {scope.workspace_id}</strong>
            <span>{l('members')} · {scope.members}</span>
            <span>{l('resources')} · {scope.rules}</span>
          </div>)}
        {needsName ? (
          <Input
            aria-label={w('roleName')}
            placeholder={w('roleName')}
            value={name}
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
          />
        ) : (
          <>
            <p>
              {l('members')} ({members.length}) · {members.map((m) => m.name).join(', ')}
            </p>
            {mode === 'preview' ? (
              <>
                {gained.map((code) => (
                  <p key={code}>+ {actionPreview(code)}</p>
                ))}
                {lost.map((code) => (
                  <p key={code}>− {actionPreview(code)}</p>
                ))}
              </>
            ) : (
              <p>{w('retireConfirm')}</p>
            )}
            {needsConfirmation && (
              <Checkbox checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)}>
                {l('loss')}
              </Checkbox>
            )}
          </>
        )}
      </Modal>
    </div>
  );
}
