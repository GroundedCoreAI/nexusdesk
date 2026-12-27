import { AppstoreOutlined, ClockCircleOutlined, EllipsisOutlined, LinkOutlined, PlayCircleOutlined, SafetyCertificateOutlined, SettingOutlined } from '@ant-design/icons';
import { Button, Dropdown, Space, Tag, type MenuProps } from 'antd';
import type { ReactNode } from 'react';
import { dateTime, t } from '../../i18n';
import { StatusLabel } from '../../shared/components/StatusLabel';
import type { Collection } from './workspaceTypes';

export interface ConnectorOverviewProps {
  collection: Collection;
  icon: ReactNode;
  lastTest?: string;
  readonly: boolean;
  menu: MenuProps;
  onConfigure: () => void;
  onTest: () => void;
  onReferences: () => void;
}

export function connectorCredential(collection: Collection) {
  const spec = collection.spec;
  if (spec.stored_headers?.length || Object.keys(spec.headers_from_env ?? {}).length || spec.credential_id
    || Object.keys(spec.headers ?? {}).some(name => name.toLowerCase() === 'authorization')) return '已配置';
  return spec.auth_kind && spec.auth_kind !== 'none' ? '未配置' : '无需鉴权';
}

export function ConnectorOverview({ collection, icon, lastTest, readonly, menu, onConfigure, onTest, onReferences }: ConnectorOverviewProps) {
  const state = collection.archived ? '已归档' : !collection.enabled ? '已停用' : collection.status === 'published'
    ? '已发布' : collection.status === 'changed' ? '有未发布修改' : '未发布';
  const credential = connectorCredential(collection);
  const metrics = [
    { icon: <AppstoreOutlined />, label: '能力数量', value: collection.api_count ?? '—' },
    { icon: <LinkOutlined />, label: '引用', value: <Button type="link" onClick={onReferences}>{collection.reference_count ?? '—'}</Button> },
    { icon: <ClockCircleOutlined />, label: '最近测试', value: lastTest ? dateTime(lastTest) : '—' },
    { icon: <SafetyCertificateOutlined />, label: '凭证状态', value: <StatusLabel status={credential === '已配置' ? 'enabled' : 'unpublished'}>{t(credential)}</StatusLabel> },
  ];
  return <>
    <section className="connector-detail-hero rc-hero">
      <span className="connector-detail-icon" aria-hidden>{icon}</span>
      <div className="rc-hero-copy">
        <div className="connector-detail-title"><h1>{collection.name}</h1>
          <StatusLabel status={collection.archived || !collection.enabled ? 'disabled' : collection.status || 'unpublished'}>{t(state)}</StatusLabel>
        </div>
        <div className="connector-detail-protocol"><Tag className="connector-kind external">{t('外部连接器')}</Tag> <span>· {t('HTTP / OpenAPI')}</span></div>
        {collection.description && <p>{collection.description}</p>}
      </div>
      <Space wrap className="connector-detail-actions">
        <Button icon={<SettingOutlined aria-hidden />} disabled={readonly} onClick={onConfigure}>{t('连接配置')}</Button>
        <Button icon={<PlayCircleOutlined aria-hidden />} disabled={readonly || !collection.enabled} onClick={onTest}>{t('测试连接')}</Button>
        <Dropdown trigger={['click']} menu={menu}><Button icon={<EllipsisOutlined />} aria-label={t('更多操作')} /></Dropdown>
      </Space>
    </section>
    <section className="connector-detail-metrics">
      {metrics.map(metric => <div key={metric.label}>
        <span className="connector-detail-metric-icon" aria-hidden>{metric.icon}</span>
        <div><span>{t(metric.label)}</span><strong>{metric.value}</strong></div>
      </div>)}
    </section>
  </>;
}
