import { ApiOutlined, CloudOutlined, EllipsisOutlined, ImportOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { Alert, Button, Dropdown, Modal, Pagination, Select, Space, Table, Tag, type MenuProps } from 'antd';
import { useEffect, useState, type ReactNode } from 'react';
import { t, errorText } from '../../i18n';
import { api } from '../../shared/api/client';
import { ResourceHero } from '../../shared/components/ResourceHero';
import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { ROOT, type Collection, type Page } from './workspaceTypes';

interface PlatformTool {
  id: string;
  name: string;
  display_name?: string;
  description?: string;
  enabled: boolean;
}

interface PlatformConnector {
  id: string;
  kind: 'builtin' | 'configured';
  status: string;
  api_count: number;
  tools: PlatformTool[];
}

interface Connector {
  id: string;
  name: string;
  code: string;
  description: string;
  type: 'internal' | 'external';
  protocol: 'handler' | 'http';
  status: string;
  capabilities: number;
  collection?: Collection;
  tools?: PlatformTool[];
}

export interface ConnectorCatalogProps {
  admin: boolean;
  revision: number;
  icons: Record<string, ReactNode>;
  onCreate: () => void;
  onImport: () => void;
  onManage: (collection: Collection) => void;
  onAuthorize: (collection: Collection) => void;
  onCopy: (collection: Collection) => void;
  onReferences: (collection: Collection) => void;
  collectionMenu: (collection: Collection) => MenuProps;
}

const pageSize = 5;
const stateText: Record<string, string> = {
  enabled: '已启用', published: '已发布', unpublished: '未发布',
  changed: '有未发布修改', disabled: '已停用', archived: '已归档',
};
const kindText = { internal: '内部', external: '外部' };
const protocolText = { handler: '内置处理器', http: 'HTTP / OpenAPI' };

export function ConnectorCatalog({
  admin, revision, icons, onCreate, onImport, onManage, onAuthorize, onCopy, onReferences, collectionMenu,
}: ConnectorCatalogProps) {
  const [collections, setCollections] = useState<Collection[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [kind, setKind] = useState<Connector['type']>();
  const [protocol, setProtocol] = useState<Connector['protocol']>();
  const [status, setStatus] = useState<string>();
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Connector>();
  const [platform, setPlatform] = useState<PlatformConnector[]>([]);
  const archived = status === 'archived';

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    async function load() {
      try {
        const items: Collection[] = [];
        let index = 1;
        let total: number;
        do {
          const result = await api<Page<Collection> & { platform?: PlatformConnector[] }>(
            `${ROOT}/collections?page=${index}&page_size=100&archived=${archived}`, { signal: controller.signal },
          );
          items.push(...result.items);
          if (index === 1 && !controller.signal.aborted) setPlatform(result.platform ?? []);
          total = result.total;
          index++;
          if (!result.items.length) break;
        } while (items.length < total);
        if (!controller.signal.aborted) setCollections(items);
      } catch (failure) {
        if (!controller.signal.aborted) {
          setCollections([]);
          setError(errorText(failure instanceof Error ? failure.message : t('加载失败')));
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [archived, revision, retry]);

  const rows = [
    ...platform.map<Connector>(row => ({
      id: row.id, name: row.kind === 'builtin' ? t('平台内置') : t('服务端配置'), code: row.id,
      description: row.kind === 'builtin' ? t('提供平台内置的知识检索与客服能力。') : t('由服务端配置的外部 API 能力。'),
      type: row.kind === 'builtin' ? 'internal' : 'external', protocol: row.kind === 'builtin' ? 'handler' : 'http',
      status: row.status || 'enabled', capabilities: row.api_count ?? row.tools.length, tools: row.tools,
    })),
    ...collections.map<Connector>(collection => ({
      id: collection.id, name: collection.name, code: collection.spec.name,
      description: collection.description, type: 'external', protocol: 'http',
      status: collection.archived ? 'archived' : !collection.enabled ? 'disabled' : collection.status || 'unpublished',
      capabilities: collection.api_count ?? 0, collection,
    })),
  ].filter(row => (!kind || kind === row.type) && (!protocol || protocol === row.protocol) && (!status || status === row.status)
    && [row.name, row.code, row.description, protocolText[row.protocol], t(protocolText[row.protocol]),
      ...(row.tools ?? []).flatMap(tool => [tool.name, tool.display_name ?? '', tool.description ?? ''])]
      .some(value => value?.toLocaleLowerCase().includes(query)));
  const currentPage = Math.min(page, Math.max(1, Math.ceil(rows.length / pageSize)));

  return <div className="connector-center">
    <ResourceHero title={t('连接器中心')} description={t('统一管理平台内部能力与外部系统连接，供 AI 员工和 Skill 安全调用。')} icon={<ApiOutlined />} />
    <div className="connector-toolbar">
      <SearchField placeholder={t('搜索连接器名称、协议或描述')} value={search} enterButton={t('搜索')}
        onChange={event => setSearch(event.target.value)} onSearch={value => { setQuery(value.trim().toLocaleLowerCase()); setPage(1); }} />
      <Select allowClear aria-label={t('连接类型')} placeholder={t('连接类型')} value={kind}
        onChange={value => { setKind(value); setPage(1); }}
        options={Object.entries(kindText).map(([value, label]) => ({ value, label: t(label) }))} />
      <Select allowClear aria-label={t('协议类型')} placeholder={t('协议类型')} value={protocol}
        onChange={value => { setProtocol(value); setPage(1); }}
        options={Object.entries(protocolText).map(([value, label]) => ({ value, label: t(label) }))} />
      <Select allowClear aria-label={t('状态')} placeholder={t('状态')} value={status}
        onChange={value => { setStatus(value); setPage(1); }}
        options={Object.entries(stateText).map(([value, label]) => ({ value, label: t(label) }))} />
      <Button icon={<ReloadOutlined />} onClick={() => {
        setSearch(''); setQuery(''); setKind(undefined); setProtocol(undefined); setStatus(undefined); setPage(1);
      }}>{t('重置')}</Button>
      <Space className="connector-create" size={4}>
        <Button type="primary" icon={<PlusOutlined />} disabled={!admin} onClick={onCreate}>{t('新建连接器')}</Button>
        <Button icon={<ImportOutlined />} disabled={!admin} onClick={onImport} aria-label={t('导入')} title={t('导入')} />
      </Space>
    </div>
    {error && <Alert type="error" showIcon title={error}
      action={<Button onClick={() => setRetry(value => value + 1)}>{t('重试')}</Button>} />}
    <Table<Connector> className="connector-table" rowKey="id" loading={loading} pagination={false}
      scroll={{ x: 990 }} dataSource={rows.slice((currentPage - 1) * pageSize, currentPage * pageSize)} columns={[
        { title: t('连接器'), width: '22%', render: (_, row) => <div className="connector-identity">
          <span aria-hidden>{row.collection ? (icons[row.collection.icon] ?? <ApiOutlined />) : <CloudOutlined />}</span>
          <div><strong>{row.name}</strong><small>{row.code || row.id}</small></div>
        </div> },
        { title: t('类型 / 协议'), width: '13%', render: (_, row) => <>
          <Tag className={'connector-kind ' + row.type}>{t(kindText[row.type])}</Tag>
          <div className="connector-protocol">{t(protocolText[row.protocol])}</div>
        </> },
        { title: t('描述'), render: (_, row) => row.description || '—' },
        { title: t('能力数量'), width: 110, align: 'center', render: (_, row) => <strong className="connector-count">{row.capabilities}</strong> },
        { title: t('状态'), width: 115, render: (_, row) => <StatusLabel
          status={row.status === 'archived' ? 'disabled' : row.status}>{t(stateText[row.status] ?? row.status)}</StatusLabel> },
        { title: t('引用'), width: 68, align: 'center', render: (_, row) => row.collection
          ? <Button type="link" onClick={() => onReferences(row.collection!)}>{row.collection.reference_count ?? 0}</Button> : '—' },
        { title: t('操作'), width: 164, render: (_, { collection, ...row }) => <Space size={2}>
          <Button type="link" onClick={() => collection ? onManage(collection) : setSelected(row)}>{t('管理')}</Button>
          {collection && <>
            <Button type="link" disabled={!admin || collection.archived} onClick={() => onAuthorize(collection)}>{t('鉴权')}</Button>
            <Dropdown trigger={['click']} menu={(() => {
              const menu = collectionMenu(collection);
              return { items: [{ key: 'copy', label: t('复制'), disabled: !admin }, ...(menu.items ?? [])],
                onClick: event => event.key === 'copy' ? onCopy(collection) : menu.onClick?.(event) };
            })()}>
              <Button type="text" icon={<EllipsisOutlined />} aria-label={t('更多操作') + ' ' + row.name} />
            </Dropdown>
          </>}
        </Space> },
      ]} />
    <div className="connector-pagination"><span>{t('共 {{count}} 个连接器', { count: rows.length })}</span>
      <Pagination current={currentPage} pageSize={pageSize} total={rows.length} showSizeChanger={false} onChange={setPage} />
    </div>
    {/* Capability names, descriptions and status do not fit the 520px default:
        the table used to overflow the dialog and clip the status column. */}
    <Modal open={!!selected} title={selected?.name} width={760} onCancel={() => setSelected(undefined)} footer={null}>
      <p className="connector-tools-meta">
        <code>{selected?.code || selected?.id}</code>
        {selected?.description && <span>{selected.description}</span>}
      </p>
      <Table className="connector-tools-table" rowKey="id" size="small" pagination={false}
        tableLayout="fixed" dataSource={selected?.tools ?? []} columns={[
          { title: t('名称'), width: 220, render: (_, tool) => <div className="connector-tool-name">
            <strong>{tool.display_name || tool.name}</strong>
            {tool.display_name && tool.display_name !== tool.name && <code>{tool.name}</code>}
          </div> },
          { title: t('描述'), render: (_, tool) => <span className="connector-tool-desc">{tool.description || '—'}</span> },
          { title: t('状态'), width: 96, render: (_, tool) => <StatusLabel status={tool.enabled ? 'enabled' : 'disabled'}>
            {t(tool.enabled ? '已启用' : '已停用')}</StatusLabel> },
        ]} />
    </Modal>
  </div>;
}
