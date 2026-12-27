import { useEffect, useState } from 'react';
import {
  Alert,
  Avatar,
  Button,
  Drawer,
  Dropdown,
  Empty,
  Input,
  Modal,
  Select,
  Spin,
  Table,
  Tabs,
  Tag,
  Tree,
} from 'antd';
import type { TreeDataNode } from 'antd';
import {
  ApartmentOutlined,
  ArrowLeftOutlined,
  CheckOutlined,
  ClockCircleOutlined,
  DeleteOutlined,
  EditOutlined,
  EllipsisOutlined,
  FolderOutlined,
  LockOutlined,
  PlusOutlined,
  SafetyCertificateOutlined,
  SearchOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { useTranslation } from 'react-i18next';
import {
  changeDepartment,
  directoryNodes,
  type Department,
  type DepartmentEdit,
  type DepartmentReview,
  type Directory,
  type DirectoryMember,
} from '../../shared/api/organization';
import type { DepartmentSelection } from '../../shared/api/rolesConsole';
import './org.css';

export interface OrganizationPageProps {
  workspace: string;
  onMemberOpen: (id: string) => void;
  onBatch: (selection: DepartmentSelection) => void;
  onGuardChange?: (guard: (() => boolean) | null) => void;
  nodeId?: string;
  namespace?: string;
  onNodeChange?: (id: string, namespace: string) => void;
}
type Mode = 'create' | 'edit' | 'retire' | 'add' | 'remove' | 'transfer';
const keyOf = (n: Department) => [n.source, n.namespace, n.id].join('/');
const matches = (name: string, q: string) =>
  name.toLocaleLowerCase().includes(q.trim().toLocaleLowerCase());

function ancestry(node: Department, items: Department[]) {
  const path = [node];
  while (path[0].parent_id) {
    const p = items.find(
      (n) => n.id === path[0].parent_id && n.namespace === node.namespace && n.source === node.source,
    );
    if (!p || path.includes(p)) break;
    path.unshift(p);
  }
  return path;
}

export function OrganizationPage({
  workspace,
  onMemberOpen,
  onBatch,
  onGuardChange,
  nodeId,
  namespace,
  onNodeChange,
}: OrganizationPageProps) {
  const { t, i18n } = useTranslation();
  const label = (id: string) => t('orgConsole.' + id);
  const date = (value: string) =>
    new Date(value).toLocaleString(i18n.language, { dateStyle: 'medium', timeStyle: 'short' });
  const [directory, setDirectory] = useState<Directory>();
  const [reload, setReload] = useState(0);
  const [failed, setFailed] = useState(false);
  const [current, setCurrent] = useState(nodeId);
  const [pane, setPane] = useState(!!nodeId);
  const [details, setDetails] = useState(false);
  const [expanded, setExpanded] = useState<string[]>();
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [tab, setTab] = useState('members');
  const [checked, setChecked] = useState<string[]>([]);
  const [mode, setMode] = useState<Mode>();
  const [draft, setDraft] = useState<DepartmentEdit>({});
  const [review, setReview] = useState<DepartmentReview & { key: string }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    directoryNodes(workspace, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setDirectory(data);
        setExpanded((prev) => prev ?? ['enterprise', ...data.items.map(keyOf)]);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setDirectory(undefined);
          setFailed(true);
        }
      });
    return () => controller.abort();
  }, [workspace, reload]);
  useEffect(() => {
    setCurrent(nodeId);
    setPane(!!nodeId);
    setChecked([]);
    setQuery('');
    setTab('members');
    setMode(undefined);
  }, [nodeId, namespace]);
  useEffect(() => {
    if (!mode) return;
    const unload = (event: BeforeUnloadEvent) => event.preventDefault();
    onGuardChange?.(() => !busy && window.confirm(label('discard')));
    window.addEventListener('beforeunload', unload);
    return () => {
      onGuardChange?.(null);
      window.removeEventListener('beforeunload', unload);
    };
  }, [mode, busy, onGuardChange, t]);
  const retry = <Button onClick={() => setReload((r) => r + 1)}>{label('retry')}</Button>;
  if (!directory)
    return failed ? <Alert type="error" title={label('failed')} action={retry} /> : <Spin />;
  const { members, sync, revision } = directory;
  const items = directory.items.filter(n => n.source === 'local' || sync.status === 'ready');
  const local = items.filter((n) => n.source === 'local');
  const node =
    current ? items.find((n) => n.id === current && (!namespace || namespace === n.namespace)) : items[0];
  const editable = node?.source === 'local';
  const children = items.filter(
    (n) => n.parent_id === node?.id && n.namespace === node?.namespace && n.source === node?.source,
  );
  const direct = members.filter((m) => node?.member_ids.includes(m.id));
  const lead = direct.find((m) => m.id === node?.lead_user_id);
  const userName = (id: string) => members.find((m) => m.id === id)?.name;
  const roles = (m: DirectoryMember) => m.roles.map(name => ['admin', 'operator', 'viewer'].includes(name) ? label(name) : name);
  const counts = new Map<string, number>();
  for (const m of direct)
    if (m.enabled) for (const role of new Set(roles(m))) counts.set(role, (counts.get(role) ?? 0) + 1);
  const path = (n: Department) =>
    ancestry(n, items)
      .map((p) => p.name)
      .join(' / ');
  function select(n: Department) {
    setCurrent(n.id);
    setPane(true);
    setTab('members');
    setChecked([]);
    setQuery('');
    setDetails(false);
    setExpanded((prev) => [...new Set([...(prev ?? []), ...ancestry(n, items).map(keyOf)])]);
    if (n.id !== nodeId || n.namespace !== namespace) onNodeChange?.(n.id, n.namespace);
  }
  function open(action: Mode, ids: string[] = checked) {
    setMode(action);
    setReview(undefined);
    setError('');
    if (action === 'create') setDraft({ name: '' });
    else if (!node) return;
    else if (action === 'edit')
      setDraft({
        id: node.id,
        name: node.name,
        parent_id: node.parent_id,
        lead_user_id: node.lead_user_id,
      });
    else if (action === 'retire') setDraft({ id: node.id, retire: true });
    else setDraft({ id: node.id, operation: action, member_ids: action === 'add' ? [] : ids });
  }
  async function submit() {
    setBusy(true);
    setError('');
    try {
      let confirmation = review;
      if (mode === 'retire' && !confirmation) {
        const preview = await changeDepartment(workspace, revision, draft);
        confirmation = { ...preview, key: crypto.randomUUID() };
        setReview(confirmation);
      }
      const result = await changeDepartment(workspace, revision, draft, confirmation);
      if (!confirmation) setReview({ ...result, key: crypto.randomUUID() });
      else {
        onGuardChange?.(null);
        setMode(undefined);
        setDirectory(undefined);
        setChecked([]);
        setReload((r) => r + 1);
        if (mode === 'create' && result.id) {
          setCurrent(result.id);
          setPane(true);
          onNodeChange?.(result.id, 'local');
        }
        if (mode === 'retire') {
          setPane(false);
          setCurrent(undefined);
          onNodeChange?.('', 'local');
        }
      }
    } catch (e) {
      const msg = String(e);
      if (msg.includes('STALE')) setReview(undefined);
      setError(
        label(
          msg.includes('NAME_UNAVAILABLE')
            ? 'duplicate'
            : msg.includes('LINK_EXISTS')
              ? 'already'
              : msg.includes('STALE')
                ? 'staleEdit'
                : 'failed',
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  function departmentTree() {
    const q = search.trim();
    const childrenByParent = new Map<string, Department[]>();
    const keys = new Set(items.map(keyOf));
    for (const item of items) {
      const parent = [item.source, item.namespace, item.parent_id].join('/');
      const key = item.parent_id && keys.has(parent) ? parent : 'enterprise';
      const group = childrenByParent.get(key) ?? [];
      group.push(item);
      childrenByParent.set(key, group);
    }
    function tree(parent: string): TreeDataNode[] {
      return (childrenByParent.get(parent) ?? [])
        .flatMap((n) => {
          const nested = tree(keyOf(n));
          if (!matches(n.name, q) && !nested.length) return [];
          return [
            {
              key: keyOf(n),
              title: (
                <span className="org-row">
                  <FolderOutlined />
                  <span title={n.name}>{n.name}</span>
                  {node === n && <CheckOutlined />}
                  <small>{n.member_ids.length}</small>
                </span>
              ),
              children: nested,
            },
          ];
        });
    }
    const departments = tree('enterprise');
    const root: TreeDataNode = {
      key: 'enterprise',
      selectable: false,
      title: <span className="org-row org-enterprise"><ApartmentOutlined />{label('root')}</span>,
      children: departments,
    };
    return (
      <section>
        <Input
          prefix={<SearchOutlined />}
          allowClear
          aria-label={label('search')}
          placeholder={label('search')}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {q && !departments.length ? (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />
        ) : (
          <Tree
            blockNode
            treeData={[root]}
            selectedKeys={node ? [keyOf(node)] : []}
            expandedKeys={q ? ['enterprise', ...items.map(keyOf)] : expanded}
            onExpand={(keys) => {
              if (!q) setExpanded(keys.map(String));
            }}
            onSelect={(_, info) => {
              const found = items.find((n) => keyOf(n) === info.node.key);
              if (found) select(found);
            }}
          />
        )}
      </section>
    );
  }
  const summary = node && (
    <div className="org-summary">
      <h3>{label('info')}</h3>
      <dl>
        <div>
          <dt>
            <FolderOutlined />
            {label('name')}
          </dt>
          <dd>{node.name}</dd>
        </div>
        <div>
          <dt>
            <ApartmentOutlined />
            {label('parent')}
          </dt>
          <dd>{ancestry(node, items).at(-2)?.name ?? label('root')}</dd>
        </div>
        <div>
          <dt>
            <SafetyCertificateOutlined />
            {label('source')}
          </dt>
          <dd>{label(node.source)}</dd>
        </div>
        {lead && (
          <div>
            <dt>
              <UserOutlined />
              {label('lead')}
            </dt>
            <dd>{lead.name}</dd>
          </div>
        )}
        <div>
          <dt>
            <TeamOutlined />
            {label('count')}
          </dt>
          <dd>{direct.length}</dd>
        </div>
        {node.created_at && (
          <div>
            <dt>
              <ClockCircleOutlined />
              {label('created')}
            </dt>
            <dd>{date(node.created_at)}</dd>
          </div>
        )}
        {!editable && sync.observed_at && (
          <div>
            <dt>
              <ClockCircleOutlined />
              {label('sync')}
            </dt>
            <dd>{date(sync.observed_at)}</dd>
          </div>
        )}
      </dl>
      <h3>{label('distribution')}</h3>
      <p>{label('overlap')}</p>
      {[...counts]
        .sort((a, b) => b[1] - a[1])
        .map(([name, n], i) => (
          <div className="org-bar" key={name}>
            <span>{name}</span>
            <b>{n}</b>
            <div>
              <i
                style={{
                  width: (n / direct.length) * 100 + '%',
                  background: ['#1759d3', '#4096ff', '#7965dd'][i % 3],
                }}
              />
            </div>
          </div>
        ))}
      {!counts.size && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
    </div>
  );
  const blocked = mode === 'retire' && !!(node?.member_ids.length || children.length || node?.lead_user_id);
  const invalid =
    blocked ||
    ((mode === 'edit' || mode === 'create') && !draft.name?.trim()) ||
    (draft.operation && !draft.member_ids?.length) ||
    (mode === 'transfer' && !draft.destination_id);
  const memberOptions = (list: DirectoryMember[]) =>
    list.map((m) => ({ value: m.id, label: m.name + (m.username ? ' · ' + m.username : '') }));
  const nodeOptions = (list: Department[]) => list.map((n) => ({ value: n.id, label: path(n) }));
  const checkedLead = !!lead && checked.includes(lead.id);
  return (
    <div className="org-wrap">
      <div className={'org-grid ' + (pane ? 'org-active' : '')}>
        <aside className="org-index">
          <div className="org-flex">
            <h3>{label('title')}</h3>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => open('create')}>
              {label('create')}
            </Button>
          </div>
          {departmentTree()}
        </aside>
        <section className="org-main">
          <Button className="org-back" icon={<ArrowLeftOutlined />} onClick={() => setPane(false)}>
            {label('title')}
          </Button>
          {!node ? (
            <Empty description={label('empty')} />
          ) : (
            <>
              <div className="org-flex">
                <span className="org-icon">
                  <FolderOutlined />
                </span>
                <div className="org-heading">
                  <h2>{node.name}</h2>
                  <small>
                    {label('root')} / {path(node)}
                  </small>
                </div>
                <Button className="org-details" onClick={() => setDetails(true)}>
                  {label('info')}
                </Button>
                {editable ? (
                  <>
                    <Button icon={<EditOutlined />} onClick={() => open('edit')}>
                      {label('edit')}
                    </Button>
                    <Button danger icon={<DeleteOutlined />} onClick={() => open('retire')}>
                      {label('retire')}
                    </Button>
                  </>
                ) : (
                  <Tag icon={<LockOutlined />}>{label('locked')}</Tag>
                )}
              </div>
              <Tabs
                activeKey={tab}
                onChange={setTab}
                items={[
                  {
                    key: 'members',
                    icon: <UserOutlined />,
                    label: label('members') + ' (' + direct.length + ')',
                  },
                  {
                    key: 'children',
                    icon: <FolderOutlined />,
                    label: label('children') + ' (' + children.length + ')',
                  },
                  { key: 'policies', icon: <SafetyCertificateOutlined />, label: label('policies') },
                ]}
              />
              {tab === 'members' && (
                <>
                  <div className="org-flex org-actions">
                    {editable && (
                      <Button type="primary" icon={<PlusOutlined />} onClick={() => open('add')}>
                        {label('add')}
                      </Button>
                    )}
                    <Button
                      disabled={!checked.length || !workspace}
                      icon={<SafetyCertificateOutlined />}
                      title={workspace}
                      onClick={() => onBatch({
                        ids: [...checked],
                        department: { id: node.id, namespace: node.namespace, name: node.name },
                      })}
                    >
                      {label('batch')}
                    </Button>
                    {editable && (
                      <Button
                        disabled={!checked.length || checkedLead}
                        icon={<DeleteOutlined />}
                        onClick={() => open('remove')}
                      >
                        {label('remove')}
                      </Button>
                    )}
                    <Input
                      allowClear
                      prefix={<SearchOutlined />}
                      aria-label={label('find')}
                      placeholder={label('find')}
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </div>
                  {checkedLead && <p>{label('clear')}</p>}
                  <Table<DirectoryMember>
                    size="middle"
                    rowKey="id"
                    scroll={{ x: 480 }}
                    pagination={{
                      pageSize: 10,
                      showTotal: (total) => t('orgConsole.total {{count}}', { count: total }),
                    }}
                    dataSource={direct.filter((m) => matches(m.name + ' ' + (m.username ?? ''), query))}
                    rowSelection={{
                      preserveSelectedRowKeys: true,
                      selectedRowKeys: checked,
                      onChange: (keys) => setChecked(keys.map(String)),
                      getCheckboxProps: (m) => ({ 'aria-label': m.name, disabled: !editable && !m.enabled }),
                    }}
                    columns={[
                      {
                        title: label('members'),
                        render: (_, m) => (
                          <button className="org-person" onClick={() => onMemberOpen(m.id)}>
                            <Avatar>{m.name.slice(0, 1)}</Avatar>
                            <span>
                              {m.name}
                              {m.username && <small>{m.username}</small>}
                            </span>
                          </button>
                        ),
                      },
                      {
                        title: label('roles'),
                        render: (_, m) => (
                          <span title={roles(m).join(', ')}>
                            {roles(m)
                              .slice(0, 2)
                              .map((r, i) => (
                                <span className="org-chip" key={i}>
                                  {r}
                                </span>
                              ))}
                            {roles(m).length > 2 ? ' +' + (roles(m).length - 2) : null}
                          </span>
                        ),
                      },
                      {
                        title: label('status'),
                        render: (_, m) => (
                          <Tag color={m.enabled ? 'green' : 'default'}>
                            {label(m.enabled ? 'enabled' : 'disabled')}
                          </Tag>
                        ),
                      },
                      {
                        width: 48,
                        render: (_, m) => (
                          <Dropdown
                            trigger={['click']}
                            menu={{
                              items: [
                                { key: 'open', label: label('open') },
                                ...(editable
                                  ? [
                                      {
                                        key: 'transfer',
                                        label: label('transfer'),
                                        disabled: m === lead || local.length < 2,
                                      },
                                      { key: 'remove', label: label('remove'), disabled: m === lead },
                                    ]
                                  : []),
                              ],
                              onClick: ({ key }) =>
                                key === 'open'
                                  ? onMemberOpen(m.id)
                                  : open(key === 'transfer' ? 'transfer' : 'remove', [m.id]),
                            }}
                          >
                            <Button type="text" aria-label={label('more')} icon={<EllipsisOutlined />} />
                          </Dropdown>
                        ),
                      },
                    ]}
                  />
                </>
              )}
              {tab === 'children' &&
                (children.length ? (
                  children.map((n) => (
                    <button className="org-child" key={keyOf(n)} onClick={() => select(n)}>
                      <FolderOutlined />
                      {n.name}
                      <small>{n.member_ids.length}</small>
                    </button>
                  ))
                ) : (
                  <Empty />
                ))}
              {tab === 'policies' && (
                <>
                  <p>{label('explain')}</p>
                  {node.policies?.length ? (
                    node.policies.map((r) => (
                      <p key={r.id}>
                        {node.namespace} / {node.name} · {label(r.effect)} · {label(r.action)} ·{' '}
                        {r.target_id} · {r.expires_at ? date(r.expires_at) : label('forever')}
                      </p>
                    ))
                  ) : (
                    <Empty />
                  )}
                </>
              )}
            </>
          )}
        </section>
        <aside className="org-aside">{summary}</aside>
        <Drawer open={details} size={400} onClose={() => setDetails(false)}>
          {summary}
        </Drawer>
        <Modal
          open={!!mode}
          title={mode === 'retire' ? label('deleteTitle') : mode && label(mode)}
          confirmLoading={busy}
          okButtonProps={{ disabled: !!invalid, danger: mode === 'retire' }}
          onCancel={() => {
            if (!busy) setMode(undefined);
          }}
          okText={label(mode === 'retire' ? 'deleteConfirm' : review ? 'confirm' : 'preview')}
          cancelText={label('cancel')}
          onOk={submit}
        >
          <fieldset disabled={busy} className="org-form">
            {error && (
              <Alert
                type="error"
                title={error}
                action={
                  <Button
                    onClick={() => {
                      setChecked([]);
                      setDirectory(undefined);
                      setMode(undefined);
                      setReload((r) => r + 1);
                    }}
                  >
                    {label('retry')}
                  </Button>
                }
              />
            )}
            {mode === 'retire' ? (
              <>
                <strong>{t('orgConsole.deleteQuestion {{name}}', { name: node?.name })}</strong>
                {blocked ? (
                  <Alert title={label('blocked')} type="warning" />
                ) : (
                  <p>{label('deleteEffect')}</p>
                )}
              </>
            ) : review ? (
              <>
                <b>
                  {review.before.join(' / ')} {review.before.length && review.after.length ? ' → ' : ''}{' '}
                  {review.after.join(' / ')}
                </b>
                {mode === 'edit' && (
                  <p>
                    {label('lead')} · {draft.lead_user_id ? userName(draft.lead_user_id) : '—'}
                  </p>
                )}
                {draft.member_ids?.map((id) => (
                  <div key={id}>
                    <b>{userName(id)}</b> · {label('retain')} ·{' '}
                    {items
                      .filter((n) => n.id !== draft.id && n.member_ids.includes(id))
                      .map((n) => label('root') + ' / ' + path(n))
                      .join(', ') || '—'}
                  </div>
                ))}
                <Alert type="info" title={label('unchanged')} />
              </>
            ) : (
              <>
                {node && mode !== 'create' && <strong>{path(node)}</strong>}
                {(mode === 'create' || mode === 'edit') && (
                  <>
                    <label>
                      {label('name')}
                      <Input
                        value={draft.name}
                        maxLength={100}
                        onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                      />
                    </label>
                    {label('parent')}
                    <Select
                      allowClear
                      placeholder={label('root')}
                      value={draft.parent_id}
                      options={nodeOptions(
                        local.filter((n) => mode === 'create' || (node && !ancestry(n, items).includes(node))),
                      )}
                      onChange={(v) => setDraft({ ...draft, parent_id: v ?? null })}
                    />
                    {mode === 'edit' && (
                      <>
                        {label('lead')}
                        <Select
                          allowClear
                          value={draft.lead_user_id}
                          options={memberOptions(direct)}
                          onChange={(v) => setDraft({ ...draft, lead_user_id: v ?? null })}
                        />
                      </>
                    )}
                  </>
                )}
                {mode === 'add' && (
                  <Select
                    mode="multiple"
                    maxCount={500}
                    aria-label={label('find')}
                      placeholder={label('find')}
                    showSearch={{ optionFilterProp: 'label' }}
                    value={draft.member_ids}
                    options={memberOptions(members.filter((m) => !direct.includes(m)))}
                    onChange={(v) => setDraft({ ...draft, member_ids: v })}
                  />
                )}
                {mode === 'transfer' && (
                  <Select
                    placeholder={label('destination')}
                    value={draft.destination_id}
                    options={nodeOptions(local.filter((n) => n !== node))}
                    onChange={(v) => setDraft({ ...draft, destination_id: v })}
                  />
                )}
              </>
            )}
          </fieldset>
        </Modal>
      </div>
    </div>
  );
}
