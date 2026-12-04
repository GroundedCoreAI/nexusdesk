import { Alert, Button, Descriptions, Empty, Input, Modal, Select, Table } from 'antd';
import { useState } from 'react';
import { t } from '../../i18n';
import { patch } from '../../shared/api/client';
import { useAccess, useAction, useResource } from '../../shared/components/ui';
import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { knowledgeWorkspace } from './knowledgeOperations';
import type { LibraryWorkspace } from './libraryData';

interface LibraryChunk {
  id: string;
  ordinal: number;
  content: string;
  source: { page_num?: number; block_num?: number; heading_path?: string[] };
  document_id: string;
  title: string;
  version: number;
  published: boolean;
}

interface Props {
  libraryId: string;
  documents: LibraryWorkspace['documents'];
  onOpenDocument: (title: string) => void;
}

const pageSize = 20;

function sourceLabel(chunk: LibraryChunk) {
  const { page_num, block_num, heading_path } = chunk.source;
  if (page_num != null) return t('Page {{number}}', { number: page_num });
  if (heading_path?.length) return heading_path.join(' / ');
  if (block_num != null) return t('Block {{number}}', { number: block_num });
  return '—';
}

export function KnowledgeLibraryChunks({ libraryId, documents, onOpenDocument }: Props) {
  const [documentId, setDocumentId] = useState<string>();
  const [view, setView] = useState<'working' | 'published'>('working');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [detail, setDetail] = useState<LibraryChunk>();
  const [editing, setEditing] = useState(false);
  const [content, setContent] = useState('');
  const { admin } = useAccess();
  const action = useAction();
  function closeDetail() {
    setEditing(false);
    setDetail(undefined);
    action.clear();
  }
  const params = new URLSearchParams({ view, q: query.trim(), limit: String(pageSize), offset: String((page - 1) * pageSize) });
  if (documentId) params.set('document_id', documentId);
  const processing = documents.some(row => (!documentId || row.document_id === documentId)
    && ['queued', 'running'].includes(row.processing));
  const resource = useResource<{ items: LibraryChunk[]; total: number }>(
    knowledgeWorkspace + '/libraries/' + libraryId + '/chunks?' + params, processing ? 3000 : 0,
  );
  const empty = processing && view === 'working' && !query.trim() ? 'knowledgeChunks.processing'
    : query.trim() || documentId ? 'knowledgeChunks.noMatches' : 'knowledgeChunks.empty';

  return <section className="kd-panel kl-section">
    <div className="kp-toolbar"><h3>{t('分片管理')}</h3></div>
    <div className="kl-chunk-filters">
      <Select allowClear aria-label={t('文档名称')} placeholder={t('knowledgeChunks.allDocuments')}
        value={documentId} onChange={value => { setDocumentId(value); setPage(1); }}
        options={documents.map(row => ({ value: row.document_id, label: row.title }))} />
      <Select aria-label={t('版本')} value={view}
        onChange={value => { setView(value); setPage(1); }}
        options={[{ value: 'working', label: t('knowledgeChunks.working') },
          { value: 'published', label: t('已发布版本') }]} />
      <SearchField allowClear maxLength={200} placeholder={t('knowledgeChunks.search')}
        value={query} onChange={event => { setQuery(event.target.value); setPage(1); }} />
    </div>
    {resource.error ? <Alert showIcon type="error" title={resource.error}
      action={<Button onClick={resource.refresh}>{t('重试')}</Button>} />
      : <Table<LibraryChunk> rowKey="id" loading={resource.loading || !resource.data}
        className="kl-chunk-table" dataSource={resource.data?.items ?? []} tableLayout="fixed"
        locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t(empty)} /> }}
        pagination={{ current: page, pageSize, total: resource.data?.total ?? 0,
          showSizeChanger: false, onChange: setPage, showTotal: total => t('{{count}} chunks', { count: total }) }}
        columns={[
          { title: t('knowledgeChunks.chunk'), width: '12%', render: (_, row) => '#' + (row.ordinal + 1) },
          { title: t('内容预览'), render: (_, row) => <div className="kl-chunk-preview">{row.content}</div> },
          { title: t('来源'), width: '24%', responsive: ['md'], render: (_, row) => <div className="kl-chunk-source"><div>{row.title}</div><small>{sourceLabel(row)}</small></div> },
          { title: t('状态'), width: '13%', responsive: ['md'], render: (_, row) => <StatusLabel status={row.published ? 'published' : 'staged'}>{t(row.published ? '已发布' : '待发布')}</StatusLabel> },
          { title: t('操作'), width: 100, render: (_, row) => <Button type="link" className="kl-chunk-details" onClick={() => setDetail(row)}>{t('查看详情')}</Button> },
        ]} />}
    <Modal open={Boolean(detail)} title={detail ? t('knowledgeChunks.chunk') + ' #' + (detail.ordinal + 1) : undefined}
      width={760} onCancel={action.busy ? undefined : closeDetail} footer={detail ? [
        <Button key="source" onClick={() => onOpenDocument(detail.title)}>{t('查看文档')}</Button>,
        editing ? <Button key="save" type="primary" loading={action.busy}
          disabled={!content.trim() || content === detail.content}
          onClick={() => void action.run(async () => {
            await patch(knowledgeWorkspace + '/libraries/' + libraryId + '/chunks/' + detail.id, { content });
            resource.refresh();
            closeDetail();
          }, '')}>{t('保存')}</Button>
          : admin && view === 'working' ? <Button key="edit" type="primary" onClick={() => {
            setContent(detail.content);
            setEditing(true);
          }}>{t('编辑')}</Button>
            : <Button key="close" type="primary" onClick={closeDetail}>{t('关闭')}</Button>,
      ] : null}>
      {detail && <>
        <Descriptions size="small" column={1} items={[
          { key: 'document', label: t('文档名称'), children: detail.title },
          { key: 'version', label: t('版本'), children: 'v' + detail.version },
          { key: 'source', label: t('来源'), children: sourceLabel(detail) },
        ]} />
        {action.error && <Alert showIcon type="error" title={action.error} />}
        {editing ? <Input.TextArea aria-label={t('内容预览')} rows={10} maxLength={200000}
          value={content} onChange={event => setContent(event.target.value)} />
          : <div className="kl-chunk-content">{detail.content}</div>}
      </>}
    </Modal>
  </section>;
}
