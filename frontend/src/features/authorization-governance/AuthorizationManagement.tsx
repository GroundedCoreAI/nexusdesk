import { currentWorkspace } from '../../shared/api/consoleScope';
import { DelegatedAssignments } from './DelegatedAssignments';
import { useEffect, useState } from 'react';
import { Button, Input, Space, Tabs } from 'antd';
import { useTranslation } from 'react-i18next';
import { SafetyCertificateOutlined } from '@ant-design/icons';
import type { DepartmentSelection } from '../../shared/api/rolesConsole';
import { MembersConsole } from './MembersConsole';
import { OrganizationPage } from './OrganizationPage';
import { RolesConsole } from './RolesConsole';
import { AuditConsole } from './AuditConsole';
import { authorizationSections, authorizationSelection } from './sections';
import './permission-console.css';
import { useAccess } from '../../shared/components/ui';
import { WorkspaceAuthorization, WorkspacePicker } from './WorkspaceAuthorization';

export interface AuthorizationManagementProps {
  route: string;
  soleWorkspace?: string;
  onGuardChange?: (guard: (() => boolean) | null) => void;
  navigate: (path: string) => void;
}

export function AuthorizationManagement({ route, navigate, onGuardChange, soleWorkspace }: AuthorizationManagementProps) {
  const { t } = useTranslation();
  const [batch, setBatch] = useState<DepartmentSelection & {workspace: string}>();
  const { admin } = useAccess();
  const params = new URLSearchParams(route.split('?')[1]);
  const section = params.get('section');
  const active = authorizationSelection(route);
  const workspace = params.get('workspace') || currentWorkspace() || soleWorkspace || 'default';
  useEffect(() => {
    if (active !== 'members' || section === 'resources') setBatch(undefined);
  }, [active, section, workspace]);
  const role = params.get('role') || undefined;
  const member = params.get('member') || undefined;
  const platform = params.get('platform') || undefined;
  const verification = params.get('view') === 'verify';
  const resource = params.get('resource') || undefined;

  function open(values: Record<string, string>) {
    navigate('/workspace-authorization?' + new URLSearchParams({ workspace, ...values }));
  }

  const resources = <WorkspaceAuthorization key={workspace + ':' + (role ?? '') + ':' + verification + ':' + member + ':' + platform}
    workspace={workspace} linkedRole={role} linkedMember={member} linkedPlatform={platform} resource={resource} initialVerification={verification}
    onResourceChange={id => open({ section: 'resources', resource: id, ...(role ? { role } : {}), ...(member ? { member } : {}), ...(platform ? { platform } : {}) })}
    onRoleFilterChange={id => open({
      section: 'resources', ...(id ? { role: id } : {}), ...(resource ? { resource } : {}),
    })} />;
  const picker = admin ? <WorkspacePicker workspace={workspace} onChange={value => {
        if (value !== workspace) open({ section: section === 'resources' ? 'resources' : active, workspace: value });
      }} /> : soleWorkspace === workspace ? null : <Space className="authorization-picker" wrap>
      <span>{t('workspaceAuthorization.workspaceName')}</span>
      <Input.Search key={workspace} enterButton={t('workspaceAuthorization.openWorkspace')}
        aria-label={t('workspaceAuthorization.workspaceName')} defaultValue={workspace}
        onSearch={value => {
          if (value.trim() && value.trim() !== workspace) open({ workspace: value.trim() });
        }} />
    </Space>;
  if (!admin) return <div className="access-control-page authorization-management">{picker}<DelegatedAssignments key={workspace} workspace={workspace}/>{resources}</div>;
  const showRules = section === 'resources' || verification || (!section && !!(resource || platform));
  const memberLink = (id?: string) => open(id ? { section: 'members', member: id } : { section: 'members' });
  const roleLink = (id: string) => open({section: 'roles', role: id});
  return <div className="authz-console">
    <header className="authz-heading">
      <span className="authz-emblem"><SafetyCertificateOutlined /></span>
      <div><h1>{t('permission.title')}</h1><p>{t('permission.description')}</p></div>
      {(active !== 'organization' || showRules) && <div className="authz-tools">{picker}</div>}
    </header>
    <Tabs className="authz-tabs" activeKey={active} items={authorizationSections()}
      onTabClick={key => { if (key !== active || showRules) open({ section:key }); }} />
    {showRules ? <div className="access-control-page authorization-management authz-secondary">
      <Button type="link" onClick={() => member ? memberLink(member) : open({section:'roles', ...(role ? {role} : {})})}>
        {t('permission.back')}
      </Button>{resources}
    </div> : active === 'organization' ?
      <OrganizationPage key={workspace} workspace={workspace} onMemberOpen={memberLink}
        nodeId={params.get('node') ?? undefined} namespace={params.get('namespace') ?? undefined}
        onNodeChange={(node, namespace) => {
          const next = new URLSearchParams(params);
          if (node) {
            next.set('node', node);
            next.set('namespace', namespace);
          } else {
            next.delete('node');
            next.delete('namespace');
          }
          navigate('/workspace-authorization?' + next.toString());
        }}
        onGuardChange={onGuardChange}
        onBatch={selection => { open({section:'members'}); setBatch({...selection, workspace}); }} /> :
      active === 'roles' ?
      <RolesConsole key={workspace} workspace={workspace} roleId={role} onRoleChange={roleLink}
        onMemberOpen={memberLink}
        onMembers={filterRole => open({section:'members',filterRole})}
        onGuardChange={onGuardChange}/> :
      active === 'audit' ? <AuditConsole key={workspace + member} workspace={workspace} member={member}
        onClearMember={() => open({section:'audit'})} onMemberOpen={memberLink} /> :
      <MembersConsole key={workspace} workspace={workspace} memberId={member}
        filterRole={params.get('filterRole') ?? undefined} batch={batch?.workspace === workspace ? batch : undefined} onGuardChange={onGuardChange}
        onMemberChange={memberLink} onRoleOpen={roleLink}
        onHistory={id => open({section:'audit',member:id})}
        onResourceOpen={id => open({section:'resources', member:id, view:'verify'})} />}
  </div>;
}
