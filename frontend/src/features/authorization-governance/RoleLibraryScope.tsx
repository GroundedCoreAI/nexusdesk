import { Button, Table, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import type { ConsoleRole } from '../../shared/api/rolesConsole';
import type { WorkspaceLibrary } from '../../shared/api/workspaceAuthorization';

export interface RoleLibraryScopeProps {
  role: ConsoleRole;
  libraries: WorkspaceLibrary[];
  selection?: string;
  onSelect: (id: string) => void;
}

export function RoleLibraryScope({ role, libraries, selection, onSelect }: RoleLibraryScopeProps) {
  const { t } = useTranslation();
  const label = (key: string) => t('roleConsole.' + key);
  const rule = (key: string) => t('workspaceAuthorization.' + key);
  const enabled = libraries.filter(item => item.enabled !== false);
  const defaults = enabled.filter(item => !item.enrolled).length;
  const browse = role.actions.includes('knowledge.browse');
  const read = role.actions.includes('knowledge.read');
  const baseline = browse && read ? 'browseRead' : browse ? 'browseOnly' : read ? 'requiresBrowse' : 'noKnowledge';
  const rows = selection ? libraries.filter(item => item.id === selection) : enabled;

  return <section className="rc-libraries">
    <div className="rc-library-summary">
      <strong>{rule('libraryAccess')}</strong>
      <span>{label('defaultAccess')} <b>{defaults}</b></span>
      <span>{rule('protectedLibrary')} <b>{enabled.length - defaults}</b></span>
    </div>
    <p>{label('scopeHint')}</p>
    <Table<WorkspaceLibrary> key={selection} size="small" rowKey="id"
      dataSource={rows} pagination={{ pageSize: 6, hideOnSinglePage: true, showSizeChanger: false }}
      columns={[
        { title: rule('library'), render: (_, item) => selection ? item.name :
          <Button type="link" onClick={() => onSelect(item.id)}>{item.name}</Button> },
        { title: label('accessMode'), render: (_, item) => item.enabled === false ? rule('DISABLED')
          : <Tag color={item.enrolled ? 'purple' : 'blue'}>
            {item.enrolled ? rule('protectedLibrary') : label('defaultAccess')}
          </Tag> },
        { title: label('roleGrants'), render: (_, item) => {
          if (item.enabled === false) return '—';
          if (!item.enrolled) return label(baseline);
          const bindings = role.rules.filter(r => r.resource_type === 'KB'
            && r.resource_id === item.id && r.state === 'ACTIVE');
          return bindings.length ? bindings.map(r =>
            <Tag key={r.id} color={r.effect === 'ALLOW' ? 'green' : 'red'}>
              {rule(r.effect)} · {rule(r.action)}
            </Tag>) : label('noLibraryGrant');
        } },
      ]} />
  </section>;
}
