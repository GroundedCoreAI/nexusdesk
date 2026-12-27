import { KnowledgeWiki } from './wiki/KnowledgeWiki';
import { KnowledgePolicyTab } from '../authorization-governance/WorkspaceAuthorization';
import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { useState } from 'react';
import { ApiOutlined, AppstoreOutlined, ArrowLeftOutlined, AuditOutlined, BookFilled, CalendarOutlined, ClockCircleOutlined, ClusterOutlined, EditOutlined, FileAddOutlined, FileTextOutlined, MoreOutlined, RobotOutlined, UploadOutlined } from '@ant-design/icons';
import { Alert, Button, Dropdown, Modal, Space, Spin, Table, Tabs, Tag } from 'antd';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { dateTime, t } from '../../i18n';
import type { KnowledgeDraft } from './CreateKnowledgePage';
import type { KnowledgeAnalytics, LibraryWorkspace } from './libraryData';
import { download, post } from '../../shared/api/client';
import { useAccess, useAction, useResource } from '../../shared/components/ui';
import { KnowledgeTrend } from './KnowledgeDashboard';
import { KnowledgeSearch } from './KnowledgeSearch';
import { KnowledgeDocumentReprocess } from './KnowledgeDocumentReprocess';
import { KnowledgeEmbeddingSummary, KnowledgeIndexSettings } from './KnowledgeIndexSettings';
import { KnowledgeLibraryChunks } from './KnowledgeLibraryChunks';
import { knowledgeWorkspace } from './knowledgeOperations';
import './knowledge-detail.css';

export interface LibraryDetail extends KnowledgeDraft {
  id: string;
  docs: string;
  chunks: string;
  agents: string;
  status: string;
  index: string;
  version: string;
  date: string;
}

const documentStrategies: Record<string, string> = {
  hybrid: 'knowledgeDocumentChunks.hybrid', fixed: '固定长度分片', recursive: '按段落分片',
  semantic: 'knowledgeDocumentChunks.semantic', llm_semantic: 'knowledgeLlmChunk.strategy',
  delimiter: 'knowledgeDocumentChunks.delimiter', page: 'knowledgeDocumentChunks.page',
  table: 'knowledgeDocumentChunks.table', faq: 'knowledgeDocumentChunks.faq',
  whole: 'knowledgeDocumentChunks.whole',
};

function documentVectorization(row: LibraryWorkspace['documents'][number], keyword: boolean) {
  if (keyword) return t('knowledgeIndex.keyword');
  if (row.embedding_count_source === 'draft') return t('knowledgeDocumentChunks.draftReady');
  if (row.embedding_count_source === 'published') return t('knowledgeDocumentChunks.embedded');
  if (row.embedding_count_source === 'building') {
    const count = row.embedded_chunk_count;
    return t('构建中') + (count == null ? '' : ' · ' + count + '/' + row.chunk_count);
  }
  return t('未构建');
}

const tabs = ['概览', '文档管理', '分片管理', '索引配置', '关联应用', '权限管理', '版本历史', '处理任务', '操作日志'];
function Metric({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) {
  return <div className="kl-metric"><span aria-hidden>{icon}</span><div><small>{t(label)}</small><strong>{value}</strong></div></div>;
}


export interface KnowledgeLibraryDetailProps {
  library: LibraryDetail;
  workspace: LibraryWorkspace;
  showDocuments?: boolean;
  onSettingsSaved: (settings: LibraryWorkspace["settings"], revision: number) => void;
  onImport: () => void;
  onBack: () => void;
}

export function KnowledgeLibraryDetail({ library, workspace, showDocuments, onImport, onBack, onSettingsSaved }: KnowledgeLibraryDetailProps) {
  const { admin } = useAccess();
  const action = useAction();
  const [publishing, setPublishing] = useState(false);
  const [search, setSearch] = useState(false);
  const [requestedTask, setRequestedTask] = useState<string>();
  const [tab, setTab] = useState(showDocuments ? 1 : 0);
  const [query, setQuery] = useState('');
  const [documentPreview, setDocumentPreview] = useState<LibraryWorkspace['documents'][number]>();
  const fileAction = useAction();
  const [reprocess, setReprocess] = useState<LibraryWorkspace['documents'][number]>();
  const markdownPath = (id: string) => knowledgeWorkspace + '/libraries/' + library.id + '/documents/' + id + '/markdown';
  const markdown = useResource<{ content: string; version: number }>(
    documentPreview ? markdownPath(documentPreview.document_id) : null,
  );

  function saveDocument(path: string) {
    void fileAction.run(async () => {
      const { blob, filename } = await download(path);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, '');
  }
  const analytics = useResource<KnowledgeAnalytics>(tab === 0 ? knowledgeWorkspace + '/analytics/overview?kb=' + library.id : null, 5000);
  const documents = workspace.documents.filter(row => row.enabled && row.document_enabled);
  const active = workspace.tasks.some(task => ['queued', 'running'].includes(task.status))
    || !!requestedTask && !workspace.tasks.some(task => task.id === requestedTask);
  const chunking = workspace.settings?.chunking;
  const strategies = { hybrid: '智能分片（自动识别标题与段落）', fixed: '固定长度分片', recursive: '按段落分片' };
  const facts = [
    ['知识库名称', library.name], ['知识库描述', library.description || '—'], ['所属业务', library.business], ['知识库类型', library.type],
    ['默认分片策略', chunking && strategies[chunking.strategy] ? t(strategies[chunking.strategy]) : '—'],
    ['分片大小', String(chunking?.size ?? '—')], ['分片重叠', String(chunking?.overlap ?? '—')],
  ];
  const metrics = [
    [<ClusterOutlined />, '当前版本', library.version], [<FileTextOutlined />, '文档数', library.docs], [<ClusterOutlined />, '分片数', library.chunks],
    [<RobotOutlined />, '关联 AI 员工', library.agents], [<CalendarOutlined />, '创建时间', dateTime(workspace.created_at)],
    [<ClockCircleOutlined />, '更新时间', library.date],
  ] as const;
  const overview = [
    [<FileTextOutlined />, '文档总数', library.docs], [<ClusterOutlined />, '分片总数', library.chunks],
    [<ApiOutlined />, '向量数量', documents.some(row => row.embedded_chunk_count == null) ? '—' : documents.reduce((sum, row) => sum + (row.embedded_chunk_count ?? 0), 0)],
    [<AppstoreOutlined />, '关联应用', '—'], [<RobotOutlined />, '关联 AI 员工', library.agents],
  ] as const;
  const taskStates: Record<string, string> = { queued: '排队中', running: '处理中', completed: '已完成', failed: '失败', cancelled: '已取消' };
  const sections = tab === 3 ? facts.slice(4) : tab === 5 ? [['访问权限', t('workspaceAuthorization.askAdmin')]] : tab === 7
    ? workspace.tasks.map(task => [t('索引构建'), t(taskStates[task.status] ?? task.status) + (task.error_code ? ' · ' + task.error_code : ''), dateTime(task.updated_at)]) : [];

  return <div className="kd-stack kl-page">
    <div className="kp-toolbar kl-toolbar"><div><Button icon={<ArrowLeftOutlined />} aria-label={t('返回')} onClick={onBack} /><h2>{t('知识库详情')}</h2></div>
      <div>
        <Button icon={<EditOutlined />} disabled>{t('编辑')}</Button>
        <Button icon={<FileAddOutlined />} disabled>{t('新建版本')}</Button>
        <Button icon={<AuditOutlined />} disabled={!admin} onClick={() => setPublishing(true)}>{t('发布管理')}</Button>
        <Button type="primary" icon={<UploadOutlined />} disabled={!admin} onClick={onImport}>{t('导入文档')}</Button>
        <Dropdown menu={{ items: [{ key: 'history', label: t('操作日志'), onClick: () => setTab(8) }, { key: 'search', label: t('检索测试'), onClick: () => setSearch(true) }] }}>
          <Button icon={<MoreOutlined />} aria-label={t('操作')} />
        </Dropdown>
      </div>
    </div>
    <section className="kd-panel kl-summary">
      <div className="kl-identity"><span className="kl-book" aria-hidden><BookFilled /></span><div>
        <div className="kl-title"><h2>{library.name}</h2><StatusLabel status={library.status === '已发布' ? 'published' : 'staged'}>{t(library.status)}</StatusLabel></div>
        <p>{library.description}</p><Tag color="blue">{t('所属业务')} · {t(library.business)}</Tag><Tag color="blue">{t('知识库类型')} · {t(library.type)}</Tag>
      </div></div>
      <div className="kl-summary-metrics">{metrics.map(([icon, label, value]) => <Metric key={label} icon={icon} label={label} value={value} />)}</div>
    </section>
    <Tabs activeKey={String(tab)} onChange={value => setTab(Number(value))} items={[0,1,2,9,3,4,5,6,7,8].map(i => ({ key: String(i), label: i === 9 ? t('wiki.name') : t(tabs[i]) }))} />
    {tab === 9 ? <KnowledgeWiki key={library.id} libraryId={library.id} admin={admin}/> : tab === 0 ? <div className="kl-overview">
      <div className="kd-stack">
        <section className="kd-panel"><h3><AuditOutlined /> {t('知识库概览')}</h3><div className="kl-overview-metrics">
          {overview.map(([icon, label, value]) => <Metric key={label} icon={icon} label={label} value={value} />)}
        </div></section>
        <KnowledgeTrend className="kl-trend" title="使用趋势" data={analytics.data?.trend ?? []} />
      </div>
      <div className="kd-stack">
        <section className="kd-panel"><h3><BookFilled /> {t('知识健康度')}</h3><div className="kl-health">
          <div className="kl-health-ring"><div><strong>—</strong></div></div>
          <div><ul>
            <li>{t('文档处理已完成')} · {documents.filter(row => row.processing === 'ready').length} / {documents.length}</li>
            <li>{t('索引状态')} · {t(library.index)}</li>
          </ul></div>
        </div></section>
        <section className="kd-panel kl-facts"><header className="kp-toolbar"><h3><FileTextOutlined /> {t('基础信息')}</h3><Button type="link" icon={<EditOutlined />} disabled>{t('编辑')}</Button></header>
          <dl><div><dt>{t('Embedding 模型')}</dt><dd><KnowledgeEmbeddingSummary workspace={workspace} /></dd></div>{facts.map(([label, value]) => <div key={label}><dt>{t(label)}</dt><dd title={value}>{value}</dd></div>)}</dl>
        </section>
      </div>
    </div> : tab === 1 ? <section className="kd-panel kl-section">
      <div className="kp-toolbar"><h3>{t('关联文档')}</h3><Button type="primary" icon={<UploadOutlined />} disabled={!admin} onClick={onImport}>{t('导入文档')}</Button></div>
      <SearchField className="kl-doc-search" allowClear placeholder={t('搜索文档名称')} value={query} onChange={event => setQuery(event.target.value)} />
      {fileAction.error && <Alert type="error" showIcon title={fileAction.error} />}
      <Table rowKey="document_id" pagination={false} tableLayout="fixed" className="kl-doc-table"
        dataSource={documents.filter(row => row.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))}
        columns={[{ title: t('文档名称'), dataIndex: 'title' }, { title: t('分片数'), dataIndex: 'chunk_count', width: '8%' },
          { title: t('分片策略'), width: '16%', render: (_, row) => {
            const label = row.chunking_strategy && documentStrategies[row.chunking_strategy];
            return label ? t(label) : '—';
          } },
          { title: t('knowledgeDocumentChunks.vectorState'), width: '15%',
            render: (_, row) => documentVectorization(row, (workspace.settings?.mode ?? 'keyword') === 'keyword') },
          { title: t('状态'), width: '11%', render: (_, row) => <StatusLabel status={row.published_version != null ? 'published' : 'staged'}>{t(row.published_version != null ? '已发布' : '待发布')}</StatusLabel> },
          { title: t('操作'), width: '29%', render: (_, row) => <Space wrap size={4}>
            {admin && <Button type="link" size="small" disabled={row.processing !== 'ready' || row.chunk_count === 0}
              onClick={() => setReprocess(row)}>{t('编辑')}</Button>}
            <Button type="link" size="small" onClick={() => setDocumentPreview(row)}>{t('knowledgeMarkdown.preview')}</Button>
            <Button type="link" size="small" disabled={fileAction.busy} onClick={() => saveDocument(markdownPath(row.document_id) + '?attachment=true')}>{t('knowledgeMarkdown.download')}</Button>
            <Button type="link" size="small" disabled={fileAction.busy || row.has_original === false} onClick={() => saveDocument(knowledgeWorkspace + '/documents/' + row.document_id + '/download')}>{t('knowledgeMarkdown.original')}</Button>
          </Space> }]} />
      {reprocess && <KnowledgeDocumentReprocess key={reprocess.document_id} workspace={workspace}
        document={reprocess} onClose={() => setReprocess(undefined)} />}
      <Modal open={Boolean(documentPreview)} title={documentPreview?.title} width={900}
        onCancel={() => setDocumentPreview(undefined)}
        footer={documentPreview ? <Button disabled={!markdown.data || fileAction.busy}
          onClick={() => saveDocument(markdownPath(documentPreview.document_id) + '?attachment=true')}>{t('knowledgeMarkdown.download')}</Button> : null}>
        {fileAction.error && <Alert type="error" showIcon title={fileAction.error} />}
        {markdown.error ? <Alert type="error" showIcon title={markdown.error}
          action={<Button onClick={markdown.refresh}>{t('重试')}</Button>} />
          : markdown.data ? <div className="kl-markdown-preview">
            <Markdown skipHtml remarkPlugins={[remarkGfm]}
              components={{ img: ({ alt }) => alt ? <span>{alt}</span> : null }}>
              {markdown.data.content}
            </Markdown>
          </div> : <Spin />}
      </Modal>
    </section> : tab === 2 ? <KnowledgeLibraryChunks key={library.id} libraryId={library.id}
      documents={documents} onOpenDocument={title => { setQuery(title); setTab(1); }} />
      : tab === 3 ? <section className="kd-panel kl-section"><h3>{t(tabs[tab])}</h3>
        <KnowledgeIndexSettings workspace={workspace} onSaved={onSettingsSaved} />
      </section> : tab === 5 && admin ? <section className="kd-panel kl-section"><h3>{t(tabs[tab])}</h3>
        <KnowledgePolicyTab id={library.id} documents={documents} />
      </section> : <section className="kd-panel kl-section"><h3>{t(tabs[tab])}</h3>
      <Table rowKey={(_, index) => String(index)} pagination={false} dataSource={sections}
        columns={[{ title:t('名称'), render:(_,row) => row[0] }, { title:t('详情'), render:(_,row) => row[1] }, { title:t('更新记录'), render:(_,row) => row[2] ?? '—' }]} />
    </section>}
    {publishing && <Modal open title={t('发布管理')} onCancel={() => { setPublishing(false); action.clear(); }}
      okText={t('发布')} confirmLoading={action.busy} okButtonProps={{ disabled: active || !documents.length }}
      onOk={() => void action.run(async () => {
        const task = await post<{ task_id: string }>(knowledgeWorkspace + '/libraries/' + library.id + '/publish');
        setRequestedTask(task.task_id);
        setTab(7);
        setPublishing(false);
      }, t('已提交'))}>
      <p>{t(active ? '构建中' : library.status)} · {t('文档数')} {documents.length}</p>
      {action.error && <p role="alert">{action.error}</p>}
    </Modal>}
    {search && <KnowledgeSearch libraryId={library.id} onClose={() => setSearch(false)} />}
  </div>;
}
