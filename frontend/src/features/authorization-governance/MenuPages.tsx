import { Alert, Button, Empty, Input, Select, Space, Spin, Tag, Tree } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { MenuDecision, WorkspaceAuthorizationClient } from '../../shared/api/workspaceAuthorization';
import { useRequest } from './workspaceRuleControls';

const ns = 'workspaceAuthorization.';
const groups: Record<string, string> = {
  enterprise: '企业工作空间', 'customer-service': '业务工作', 'service-policy': '服务策略',
  'ai-employees': 'AI 员工', tasks: '任务中心', resources: '资源中心',
  operations: '运营中心', platform: '平台工作空间', system: '系统管理',
};

export function MenuTree({ pages, value, change }: {
  pages: MenuDecision[]; value?: string; change: (id: string) => void;
}) {
  const { t } = useTranslation();
  const [query, setQuery] = useState('');
  const filtered = pages.filter(page => t(page.label_key).toLowerCase().includes(query.trim().toLowerCase()));
  const data = Array.from(new Set(filtered.map(page => page.group)), group => ({
    key: group, title: t(groups[group] ?? group), selectable: false,
    children: filtered.filter(page => page.group === group)
      .map(page => ({ key: page.resource_id, title: t(page.label_key) })),
  }));
  return <div className="authorization-menu-tree">
    <Select className="authorization-mobile-menu" showSearch optionFilterProp="label" value={value}
      aria-label={t(ns + 'menu')} onChange={change}
      options={pages.map(page => ({ label: t(page.label_key), value: page.resource_id }))} />
    <div className="authorization-desktop-menu">
      <Input.Search placeholder={t(ns + 'searchMenu')} allowClear value={query} onChange={e => setQuery(e.target.value)} />
      {data.length ? <Tree key={query} treeData={data} blockNode defaultExpandAll selectedKeys={value ? [value] : []}
        onSelect={keys => { if (keys.length) change(String(keys[0])); }} /> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
    </div>
  </div>;
}

export function MenuVerification({ client, initial }: { client: WorkspaceAuthorizationClient; initial?: string }) {
  const { t } = useTranslation();
  const [id, setId] = useState(initial);
  const request = useRequest(client.menuAccess);
  const pages = request.data?.items ?? [];
  const current = pages.find(page => page.resource_id === id) ?? pages[0];
  if (request.loading) return <Spin />;
  if (request.failed) return <Alert type="error" title={t(ns + 'menuFailed')}
    action={<Button onClick={request.refresh}>{t(ns + 'retryRules')}</Button>} />;
  if (!current) return <Empty />;
  return <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
    <Alert showIcon title={t(ns + 'checkPurpose')} description={t(ns + 'menuHint')} />
    <Space wrap>
      <Select showSearch optionFilterProp="label" style={{ width: 220 }} value={current.resource_id}
        aria-label={t(ns + 'menu')} onChange={setId}
        options={pages.map(page => ({ label: t(page.label_key), value: page.resource_id }))} />
      <Button onClick={request.refresh}>{t('刷新')}</Button>
    </Space>
    <Alert type={current.allowed ? 'success' : 'warning'} showIcon
      title={t(current.label_key) + ' · ' + t(ns + (current.allowed ? 'ALLOW' : 'DENY'))}
      description={<Space wrap>{t(ns + 'decisionSource')}
        {current.sources.map(source => <Tag key={source}>{t(ns + 'subjectType.' + source)}</Tag>)}
      </Space>} />
  </Space>;
}
