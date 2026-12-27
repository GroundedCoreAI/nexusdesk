import { ApiOutlined, BookOutlined, LayoutOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { currentWorkspace } from '../../shared/api/consoleScope';
import { MenuVerification } from './MenuPages';
import { useCallback, useMemo, useState } from 'react';
import { Alert, Button, Grid, Select, Space, Tabs } from 'antd';
import { useTranslation } from 'react-i18next';
import { useAccess } from '../../shared/components/ui';
import { ResourceAuthorizationCheck } from './AuthorizationCheck';
import { ErrorAlert, useRequest } from './workspaceRuleControls';
import type { ConsoleRole } from '../../shared/api/rolesConsole';
import { WorkspaceRulePanel } from './WorkspaceRulePanel';
import {
  authorizationWorkspaces, workspaceAuthorization,
} from '../../shared/api/workspaceAuthorization';

export function WorkspacePicker({ workspace, onChange }: { workspace: string; onChange: (workspace: string) => void }) {
  const { t } = useTranslation();
  const workspaces = useRequest(authorizationWorkspaces);
  const items = workspaces.data?.items;
  if (workspaces.loading || (items?.length === 1 && items[0].workspace_id === workspace)) return null;
  return <Space className="authorization-picker" wrap>
    <span>{t('workspaceAuthorization.workspaceName')}</span>
    <ErrorAlert failed={workspaces.failed} />
    <Select aria-label={t('workspaceAuthorization.workspaceName')} value={workspace} onChange={onChange}
      disabled={!items?.length}
      options={items?.map(row => ({ value: row.workspace_id, label: row.name }))}
      style={{ minWidth: 150 }} />
  </Space>;
}

const authorizationTabs = [
  { key: 'knowledge', icon: <BookOutlined aria-hidden />, label: 'library', type: 'KNOWLEDGE' },
  { key: 'skill', icon: <ThunderboltOutlined aria-hidden />, label: 'skill', type: 'SKILL' },
  { key: 'connector', icon: <ApiOutlined aria-hidden />, label: 'connectors', type: 'CONNECTOR' },
  { key: 'menu', icon: <LayoutOutlined aria-hidden />, label: 'menu', type: 'MENU' },
] as const;

export function RoleResources({ role, workspace, onChanged }: {
  role: ConsoleRole;
  workspace: string;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const client = useMemo(() => workspaceAuthorization(workspace), [workspace]);
  const [actions, setActions] = useState<HTMLDivElement | null>(null);
  return <div className="authorization-management rc-resources">
    <Tabs className="authorization-resources" destroyOnHidden tabBarExtraContent={<div ref={setActions} />}
      items={authorizationTabs.map(({ key, label, icon, type }) => ({
      key, icon, label: t('workspaceAuthorization.' + label),
      children: <WorkspaceRulePanel workspace={workspace} client={client} type={type} actions={actions}
        roles={[{ ...role, retired_at: null }]} fixedRole={role} onChanged={onChanged}
        initialSubject={{ type: 'ROLE', id: role.id }} />,
    }))} />
  </div>;
}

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
  const linked = roles.data?.items.find(role => !role.retired_at && (linkedRole ? role.id === linkedRole : role.builtin && role.code === linkedPlatform));
  const compact = !Grid.useBreakpoint().xl;
  const [actions, setActions] = useState<HTMLDivElement | null>(null);
  const activeTab = resource === 'tool' ? 'connector' : authorizationTabs.find(tab => tab.key === resource)?.key ?? 'knowledge';
  const subject = linked ? { type: 'ROLE' as const, id: linked.id }
    : linkedMember ? { type: 'USER' as const, id: linkedMember }
    : undefined;

  return <>
    {admin && <ErrorAlert failed={roles.failed} />}
    {admin && (linkedRole || linkedPlatform) && roles.data && !linked && <Alert showIcon type="warning"
      title={t('workspaceAuthorization.linkedRoleUnavailable')}
      action={<Button onClick={() => onRoleFilterChange()}>{t('workspaceAuthorization.clearRoleFilter')}</Button>} />}
    <Tabs className="authorization-resources workspace-surface" key={workspace} activeKey={activeTab}
      tabBarExtraContent={admin && !compact ? <div ref={setActions} /> : undefined}
      onChange={onResourceChange} items={authorizationTabs.map(({ key, label, icon, type }) => ({
        key, icon, label: t('workspaceAuthorization.' + label),
        children: admin ? roles.data && (!(linkedRole || linkedPlatform) || linked) && <WorkspaceRulePanel key={key === 'connector' && resource === 'tool' ? 'tool' : key} client={client} workspace={workspace}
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
  const workspace = currentWorkspace() || 'default';
  const client = useMemo(() => workspaceAuthorization(workspace), [workspace]);
  const roles = useRequest(client.roles);
  return <>
    <ErrorAlert failed={roles.failed} />
    {roles.data && <WorkspaceRulePanel client={client} workspace={workspace} type="KNOWLEDGE"
      fixedLibraryId={id} documentNames={new Map(documents.map(row => [row.document_id, row.title]))}
      roles={roles.data.items} />}
  </>;
}
