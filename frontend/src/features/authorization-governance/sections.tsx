import { ApartmentOutlined, AuditOutlined, SafetyCertificateOutlined, TeamOutlined } from '@ant-design/icons';
import { t } from '../../i18n';

export const authorizationSections = () => [
  { key: 'organization', label: t('permission.organization'), icon: <ApartmentOutlined /> },
  { key: 'members', label: t('permission.members'), icon: <TeamOutlined /> },
  { key: 'roles', label: t('permission.roles'), icon: <SafetyCertificateOutlined /> },
  { key: 'audit', label: t('permission.audit'), icon: <AuditOutlined /> },
];

export function authorizationSelection(path: string) {
  const params = new URLSearchParams(path.split('?')[1]);
  const key = params.get('section');
  if (key === 'resources' || params.get('view') === 'verify') {
    return params.has('member') ? 'members' : 'roles';
  }
  return authorizationSections().find(item => item.key === key)?.key ?? 'members';
}
