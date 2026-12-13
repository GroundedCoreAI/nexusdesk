import { refreshMenuAccess } from '../../app/menuAccess';
import { ApiOutlined, BookOutlined, LayoutOutlined, PlusOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { MenuVerification } from './MenuPages';
import { useCallback, useMemo, useState } from 'react';
import { Alert, Button, Drawer, Form, Grid, Input, Popconfirm, Select, Space, Table, Tabs } from 'antd';
import { useTranslation } from 'react-i18next';
import { useAccess } from '../../shared/components/ui';
import { ResourceAuthorizationCheck } from './AuthorizationCheck';
import { ErrorAlert, useMutation, useRequest } from './workspaceRuleControls';
import { WorkspaceRulePanel } from './WorkspaceRulePanel';
import {
  authorizationWorkspaces, workspaceAuthorization,
  type BusinessRole, type WorkspaceAuthorizationClient,
} from '../../shared/api/workspaceAuthorization';

function BusinessRoles({ client, roles, refresh, roleId, onRoleChange, onMemberOpen, onResourceOpen }: {
  client: WorkspaceAuthorizationClient; roles: BusinessRole[]; refresh: () => void; roleId?: string;
  onRoleChange: (id?: string) => void; onMemberOpen: (id: string) => void; onResourceOpen: (id: string) => void;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState('');
  const [search, setSearch] = useState('');
  const [creating, setCreating] = useState(false);
  const [memberId, setMemberId] = useState<string>();
  const [memberSearch, setMemberSearch] = useState('');
  const active = roles.find(role => role.id === roleId && !role.retired_at);
  const activeRoleId = active?.id;
  const assignments = useRequest(useCallback(() => activeRoleId ? client.assignments(activeRoleId)
    : Promise.resolve({ items: [] }), [client, activeRoleId]));
  const members = useRequest(useCallback(() => client.members(memberSearch), [client, memberSearch]));
  const action = useMutation();
  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    <ErrorAlert failed={assignments.failed || members.failed} error={action.error} />
    <div className="access-toolbar workspace-controls">
      <Input.Search className="access-search" allowClear placeholder={t('workspaceAuthorization.searchRoles')}
        onChange={event => setSearch(event.target.value)} />
      <Button icon={<PlusOutlined aria-hidden />} type="primary" onClick={() => setCreating(true)}>{t('workspaceAuthorization.createRole')}</Button>
    </div>
    <Drawer title={t('workspaceAuthorization.createRole')} open={creating} onClose={() => setCreating(false)}
      destroyOnHidden>
      <ErrorAlert error={action.error} />
      <Form layout="vertical" onFinish={() => void action.run(() => client.createRole(name.trim()),
        () => { setName(''); setCreating(false); refresh(); })}>
        <Form.Item label={t('workspaceAuthorization.roleName')}>
          <Input aria-label={t('workspaceAuthorization.roleName')} value={name} maxLength={100}
            onChange={event => setName(event.target.value)} />
        </Form.Item>
        <Button type="primary" htmlType="submit" disabled={!name.trim()} loading={action.busy}>
          {t('workspaceAuthorization.createRole')}
        </Button>
      </Form>
    </Drawer>
    <Table<BusinessRole> rowKey="id" dataSource={roles.filter(row => row.name.toLowerCase().includes(search.trim().toLowerCase()))} size="middle" pagination={{ pageSize: 10 }} columns={[
      { title: t('workspaceAuthorization.roleName'), dataIndex: 'name' },
      { title: t('workspaceAuthorization.status'), render: (_, row) =>
        t(row.retired_at ? 'workspaceAuthorization.retired' : 'workspaceAuthorization.ACTIVE') },
      { title: t('workspaceAuthorization.operations'), render: (_, row) => !row.retired_at
        && <Space wrap>
          <Button type="link" onClick={() => { onRoleChange(row.id); setMemberId(undefined); }}>
            {t('workspaceAuthorization.manageRole')}
          </Button>
          <Button type="link" onClick={() => onResourceOpen(row.id)}>
            {t('workspaceAuthorization.configureRolePermissions')}
          </Button>
        </Space> },
    ]} />
    {roleId && !active && <Alert showIcon type="warning" title={t('workspaceAuthorization.linkedRoleUnavailable')}
      action={<Button onClick={() => onRoleChange()}>{t('workspaceAuthorization.clearRoleFilter')}</Button>} />}
    <Drawer title={active?.name} open={!!active} onClose={() => onRoleChange()} destroyOnHidden>
      {active && <Space orientation="vertical" style={{ width: '100%' }}>
        <ErrorAlert error={action.error} />
        <Button onClick={() => onResourceOpen(active.id)}>{t('workspaceAuthorization.configureRolePermissions')}</Button>
        <Form key={active.id} layout="inline" initialValues={{ name: active.name }}
          onFinish={({ name: label }: { name: string }) => void action.run(() => client.renameRole(active.id, label), refresh)}>
          <Form.Item name="name" label={t('workspaceAuthorization.roleName')} rules={[{ required: true, whitespace: true, max: 100 }]}>
            <Input maxLength={100} />
          </Form.Item>
          <Button htmlType="submit" loading={action.busy}>{t('workspaceAuthorization.rename')}</Button>
        </Form>
        <Space wrap>
          <Select aria-label={t('workspaceAuthorization.member')} style={{ minWidth: 210 }} showSearch
            placeholder={t('workspaceAuthorization.member')} filterOption={false}
            value={memberId} onChange={setMemberId} onSearch={setMemberSearch} options={
              members.data?.items.filter(row => row.enabled && row.role
                && !assignments.data?.items.some(item => item.id === row.id))
                .map(row => ({ value: row.id, label: row.name }))
            } />
          <Button disabled={!memberId} loading={action.busy} onClick={() => {
            if (memberId) void action.run(() => client.setMember(active.id, memberId, true),
              () => { setMemberId(undefined); assignments.refresh(); refreshMenuAccess(); });
          }}>{t('workspaceAuthorization.assign')}</Button>
        </Space>
        <Table size="small" rowKey="id" dataSource={assignments.data?.items} columns={[
          { title: t('workspaceAuthorization.member'), render: (_, item) =>
            <Button type="link" onClick={() => onMemberOpen(item.id)}>{item.name}</Button> },
          { title: t('workspaceAuthorization.platformRole'), dataIndex: 'role', render: value => value
            ? t('workspaceAuthorization.' + value) : '—' },
          { title: t('workspaceAuthorization.operations'), render: (_, item) =>
            <Popconfirm title={t('workspaceAuthorization.removeConfirm')}
              onConfirm={() => void action.run(() => client.setMember(active.id, item.id, false), () => { assignments.refresh(); refreshMenuAccess(); })}>
              <Button danger type="link">{t('workspaceAuthorization.remove')}</Button>
            </Popconfirm> },
        ]} />
        <Popconfirm title={t('workspaceAuthorization.retireConfirm')}
          onConfirm={() => void action.run(() => client.retireRole(active.id), () => { onRoleChange(); refresh(); refreshMenuAccess(); })}>
          <Button danger disabled={action.busy}>{t('workspaceAuthorization.retire')}</Button>
        </Popconfirm>
      </Space>}
    </Drawer>
  </Space>;
}

export function WorkspacePicker({ workspace, onChange }: { workspace: string; onChange: (workspace: string) => void }) {
  const { t } = useTranslation();
  const workspaces = useRequest(authorizationWorkspaces);
  return <Space>
    <ErrorAlert failed={workspaces.failed} />
    <Select aria-label={t('workspaceAuthorization.workspaceName')} value={workspace} onChange={onChange}
      loading={!workspaces.data && !workspaces.failed} disabled={(workspaces.data?.items.length ?? 0) <= 1}
      options={workspaces.data?.items.map(row => ({ value: row.workspace_id, label: row.name }))}
      style={{ minWidth: 150 }} />
  </Space>;
}

export interface BusinessRoleManagementProps {
  workspace: string;
  roleId?: string;
  onRoleChange: (id?: string) => void;
  onMemberOpen: (id: string) => void;
  onResourceOpen: (id: string) => void;
}

export function BusinessRoleManagement({ workspace, ...links }: BusinessRoleManagementProps) {
  const client = useMemo(() => workspaceAuthorization(workspace), [workspace]);
  const roles = useRequest(client.roles);
  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    <ErrorAlert failed={roles.failed} />
    {roles.data && <BusinessRoles key={workspace} client={client} roles={roles.data.items}
      refresh={roles.refresh} {...links} />}
  </Space>;
}

const authorizationTabs = [
  { key: 'knowledge', icon: <BookOutlined aria-hidden />, label: 'library', type: 'KNOWLEDGE' },
  { key: 'skill', icon: <ThunderboltOutlined aria-hidden />, label: 'skill', type: 'SKILL' },
  { key: 'connector', icon: <ApiOutlined aria-hidden />, label: 'connectors', type: 'CONNECTOR' },
  { key: 'menu', icon: <LayoutOutlined aria-hidden />, label: 'menu', type: 'MENU' },
] as const;

export interface WorkspaceAuthorizationProps {
  workspace: string;
  linkedRole?: string;
  linkedMember?: string;
  linkedPlatform?: string;
  resource?: string;
  onResourceChange: (id: string) => void;
  initialVerification?: boolean;
  onRoleFilterChange: (id?: string) => void;
}

export function WorkspaceAuthorization({ workspace, linkedRole, linkedMember, linkedPlatform, resource, initialVerification = false, onRoleFilterChange, onResourceChange }: WorkspaceAuthorizationProps) {
  const { t } = useTranslation();
  const { admin } = useAccess();
  const client = useMemo(() => workspaceAuthorization(workspace), [workspace]);
  const roles = useRequest(useCallback(() => admin ? client.roles() : Promise.resolve(undefined), [admin, client]));
  const linked = roles.data?.items.find(role => role.id === linkedRole && !role.retired_at);
  const compact = !Grid.useBreakpoint().xl;
  const [actions, setActions] = useState<HTMLDivElement | null>(null);
  const activeTab = resource === 'tool' ? 'connector' : authorizationTabs.find(tab => tab.key === resource)?.key ?? 'knowledge';
  const subject = linked ? { type: 'BUSINESS_ROLE' as const, id: linked.id }
    : linkedMember ? { type: 'USER' as const, id: linkedMember }
    : linkedPlatform ? { type: 'ROLE' as const, id: linkedPlatform } : undefined;

  return <>
    {admin && <ErrorAlert failed={roles.failed} />}
    {admin && linkedRole && roles.data && !linked && <Alert showIcon type="warning"
      title={t('workspaceAuthorization.linkedRoleUnavailable')}
      action={<Button onClick={() => onRoleFilterChange()}>{t('workspaceAuthorization.clearRoleFilter')}</Button>} />}
    <Tabs className="authorization-resources workspace-surface" key={workspace} activeKey={activeTab}
      tabBarExtraContent={admin && !compact ? <div ref={setActions} /> : undefined}
      onChange={onResourceChange} items={authorizationTabs.map(({ key, label, icon, type }) => ({
        key, icon, label: t('workspaceAuthorization.' + label),
        children: admin ? roles.data && <WorkspaceRulePanel key={key === 'connector' && resource === 'tool' ? 'tool' : key} client={client} workspace={workspace}
          actions={activeTab === key ? (compact ? 'inline' : actions) : null} type={type} roles={roles.data.items} legacyTool={key === 'connector' && resource === 'tool'}
          initialSubject={subject} onClearLinkedRole={subject ? () => onRoleFilterChange() : undefined}
          initialVerification={initialVerification && key === activeTab} />
          : key === 'menu' ? <MenuVerification client={client} />
          : <ResourceAuthorizationCheck workspace={workspace} key={resource} resource={key === 'connector' && resource === 'tool' ? 'tool' : key} />,
      }))} />
  </>;
}

export function KnowledgePolicyTab({ id, documents }: {
  id: string; documents: { document_id: string; title: string }[];
}) {
  const client = useMemo(() => workspaceAuthorization('default'), []);
  const roles = useRequest(client.roles);
  return <>
    <ErrorAlert failed={roles.failed} />
    {roles.data && <WorkspaceRulePanel client={client} workspace="default" type="KNOWLEDGE"
      fixedLibraryId={id} documentNames={new Map(documents.map(row => [row.document_id, row.title]))}
      roles={roles.data.items} />}
  </>;
}
