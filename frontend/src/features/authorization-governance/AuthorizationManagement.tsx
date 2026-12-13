import { Grid, Input, Space, Tabs } from 'antd';
import { useTranslation } from 'react-i18next';
import { MembersPage, RolesPage } from '../access-control/AccessControlPages';
import { useAccess } from '../../shared/components/ui';
import { WorkspaceAuthorization, WorkspacePicker } from './WorkspaceAuthorization';

export interface AuthorizationManagementProps {
  route: string;
  navigate: (path: string) => void;
}

export function AuthorizationManagement({ route, navigate }: AuthorizationManagementProps) {
  const { t } = useTranslation();
  const narrow = !Grid.useBreakpoint().md;
  const { admin } = useAccess();
  const params = new URLSearchParams(route.split('?')[1]);
  const section = params.get('section');
  const active = admin && (section === 'members' || section === 'roles') ? section : 'resources';
  const workspace = params.get('workspace') || 'default';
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
  const picker = <Space className="authorization-picker" wrap>
      <span>{t('workspaceAuthorization.workspaceName')}</span>
      {admin ? <WorkspacePicker workspace={workspace} onChange={value => {
        if (value !== workspace) open({ section: active, workspace: value });
      }} /> : <Input.Search key={workspace} enterButton={t('workspaceAuthorization.openWorkspace')}
        aria-label={t('workspaceAuthorization.workspaceName')} defaultValue={workspace}
        onSearch={value => {
          if (value.trim() && value.trim() !== workspace) open({ workspace: value.trim() });
        }} />}
    </Space>;
  return <div className="access-control-page authorization-management">
    {admin && narrow && picker}
    {admin ? <Tabs tabBarExtraContent={narrow ? undefined : picker} activeKey={active} destroyOnHidden onChange={section => open({ section })}
      items={[
        { key: 'members', label: t('成员管理'), children:
          <MembersPage key={workspace} workspace={workspace} memberId={member}
            onMemberChange={id => open(id ? { section: 'members', member: id } : { section: 'members' })}
            onResourceOpen={id => open({ section: 'resources', member: id })}
            onRoleOpen={id => open({ section: 'roles', role: id })} /> },
        { key: 'roles', label: t('角色与权限'), children:
          <RolesPage key={workspace} initialTab={params.get('tab') || undefined} workspace={workspace} roleId={role}
            onRoleChange={id => open(id ? { section: 'roles', role: id } : { section: 'roles' })}
            onMemberOpen={id => open({ section: 'members', member: id })}
            onPlatformOpen={id => open({ section: 'resources', platform: id, resource: 'menu' })}
            onResourceOpen={id => open({ section: 'resources', role: id })} /> },
        { key: 'resources', label: t('workspaceAuthorization.title'), children: resources },
      ]} /> : <>{picker}{resources}</>}
  </div>;
}
