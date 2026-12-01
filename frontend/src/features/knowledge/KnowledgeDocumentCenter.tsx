import { useRef, useState } from 'react';
import { Alert, Button, Dropdown, Input, Modal, Popconfirm, Select, Table, Tag, Tree } from 'antd';
import {
  CloudUploadOutlined, DeleteOutlined, DownloadOutlined, EllipsisOutlined, EyeOutlined,
  FileTextOutlined, FolderFilled, FolderOpenOutlined, FolderOutlined, PlusOutlined,
  FilterOutlined, LinkOutlined,
} from '@ant-design/icons';
import { dateTime, t } from '../../i18n';
import { SearchField } from '../../shared/components/SearchField';
import { api, download, patch, post, upload, type KnowledgeBase } from '../../shared/api/client';
import { useAccess, useResource } from '../../shared/components/ui';
import './knowledge-document-center.css';

const root = '/knowledge-workspace';
const rootDirectory = 'root';
interface Folder { id: string; name: string; parent_id: string | null }
interface DocumentRow {
  id: string; title: string; filename: string | null; file_size: number | null; updated_at: string;
  library_count: number; processing: string; error_code?: string;
}
interface DocumentPage { items: DocumentRow[]; total: number }
interface DocumentDetail extends DocumentRow { chunks: { content: string }[]; libraries: { kb_id: string; name: string; enabled?: boolean }[] }
const states: Record<string, string> = { queued: '排队中', running: '处理中', ready: '解析完成', failed: '失败', cancelled: '已取消' };
const format = (file: DocumentRow) => file.filename?.includes('.') ? file.filename.split('.').at(-1)?.toUpperCase() ?? '—' : '—';
const size = (bytes: number | null) => bytes == null ? '—' : bytes >= 1048576 ? (bytes / 1048576).toFixed(1) + ' MB' : (bytes / 1024).toFixed(1) + ' KB';

export function KnowledgeDocumentCenter() {
  const uploadInput = useRef<HTMLInputElement>(null);
  const { admin } = useAccess();
  const [folder, setFolder] = useState('');
  const [query, setQuery] = useState('');
  const [reference, setReference] = useState('all');
  const [selected, setSelected] = useState<React.Key[]>([]);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [dialog, setDialog] = useState<'new' | 'rename' | 'deleteFolder' | 'move' | 'existing' | 'delete'>();
  const [target, setTarget] = useState('');
  const [previewId, setPreviewId] = useState<string>();
  const [duplicateId, setDuplicateId] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ error: boolean; lines: string[] }>();
  const folders = useResource<Folder[]>(root + '/folders');
  const capabilities = useResource<{ local_formats: string[]; external_parser: boolean; max_bytes: number }>(root + '/capabilities');
  const params = new URLSearchParams({ q: query.trim(), offset: String((page - 1) * pageSize), limit: String(pageSize), include_deleted: 'false' });
  if (folder) params.set('folder', folder);
  if (reference !== 'all') params.set('referenced', String(reference === 'used'));
  const documents = useResource<DocumentPage>(root + '/documents?' + params, 3000);
  const detail = useResource<DocumentDetail>(previewId ? root + '/documents/' + previewId : null, 3000);
  const libraries = useResource<KnowledgeBase[]>(dialog === 'existing' ? '/knowledge-bases' : null);
  const directories = folders.data ?? [];
  const files = documents.data?.items ?? [];
  const preview = detail.data ?? files.find(file => file.id === previewId);
  const selection = files.filter(file => selected.includes(file.id));
  const folderOptions = [{ value: rootDirectory, label: t('docsCenter.all') }, ...directories.map(item => ({ value: item.id, label: item.name }))];
  const folderName = directories.find(item => item.id === folder)?.name ?? t('docsCenter.all');

  function directoryTree(parent: string | null): import('antd').TreeDataNode[] {
    return directories.filter(item => item.parent_id === parent).map(item => ({
      key: item.id, title: item.name, icon: <FolderFilled />, children: directoryTree(item.id),
    }));
  }

  function resetPage() {
    setPage(1);
    setSelected([]);
  }

  function open(action: typeof dialog) {
    setTarget(action === 'rename' ? folderName : '');
    setDialog(action);
    setFeedback(undefined);
    setDuplicateId(undefined);
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setFeedback(undefined);
    try { await action(); }
    catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setFeedback({ error: true, lines: [message.includes('knowledge_folder_name_exists') ? t('docsCenter.folderNameExists') : message] });
    }
    finally { setBusy(false); }
  }

  async function confirm() {
    await run(async () => {
      if (dialog === 'new') {
        await post(root + '/folders', { name: target.trim(), parent_id: folder || null });
        folders.refresh();
      } else if (dialog === 'rename') {
        await patch(root + '/folders/' + folder, { name: target.trim() });
        folders.refresh();
      } else if (dialog === 'deleteFolder') {
        try {
          await api(root + '/folders/' + folder, { method: 'DELETE' });
        } catch (error) {
          if (String(error).includes('knowledge_folder_not_empty')) throw new Error(t('docsCenter.folderNotEmpty'));
          throw error;
        }
        setFolder('');
        resetPage();
        folders.refresh();
      } else if (dialog === 'existing') {
        const result = await post<{ linked: unknown[]; skipped: { reason: string }[] }>(root + '/libraries/' + target + '/documents',
          { document_ids: selection.map(file => file.id) });
        setFeedback({ error: Boolean(result.skipped.length), lines: [t('docsCenter.linked {{count}}', { count: result.linked.length }), ...result.skipped.map(item => item.reason)] });
      } else {
        const failures: string[] = [];
        for (const file of selection) {
          const path = root + '/documents/' + file.id;
          try {
            if (dialog === 'move') await patch(path, { folder_id: target === rootDirectory ? null : target });
            if (dialog === 'delete') await api(path + '?only_unreferenced=true', { method: 'DELETE' });
          } catch (error) { failures.push((file.filename || file.title) + ' · ' + String(error)); }
        }
        if (failures.length) setFeedback({ error: true, lines: failures });
      }
      setSelected([]);
      setDialog(undefined);
      documents.refresh();
    });
  }

  async function uploadFiles(chosen: File[]) {
    if (!chosen.length) return;
    await run(async () => {
      setDuplicateId(undefined);
      const lines: string[] = [];
      let failed = false;
      for (const file of chosen) {
        try {
          if (capabilities.data && file.size > capabilities.data.max_bytes) throw new Error(t('docsCenter.tooLarge'));
          const options = new URLSearchParams({ filename: file.name, mode: 'manual' });
          if (folder) options.set('folder', folder);
          await upload(root + '/uploads?' + options, file);
        } catch (error) {
          const detail = String(error);
          const match = /document_already_uploaded:([0-9a-f-]{36})/i.exec(detail);
          if (match) {
            setDuplicateId(match[1]);
            lines.push(file.name + ' · ' + t('docsCenter.duplicate'));
          }
          else { failed = true; lines.push(file.name + ' · ' + detail); }
        }
      }
      setFeedback(lines.length ? { error: failed, lines } : undefined);
      if (page !== 1) resetPage();
      documents.refresh();
    });
  }

  async function unlink(kbId: string, documentId: string) {
    await run(async () => {
      await api(root + '/libraries/' + kbId + '/documents/' + documentId, { method: 'DELETE' });
      detail.refresh();
      documents.refresh();
    });
  }

  async function saveFile(file: DocumentRow) {
    await run(async () => {
      const { blob, filename } = await download(root + '/documents/' + file.id + '/download');
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }

  return <div className="kdoc-layout">
    <aside className="kdoc-surface kdoc-directory">
      <div className="kdoc-heading"><h2>{t('docsCenter.directory')}</h2><Button disabled={!admin || busy} type="text" icon={<PlusOutlined />} aria-label={t('docsCenter.newFolder')} onClick={() => open('new')} />
        <Dropdown menu={{ items: [
          { key: 'rename', label: t('docsCenter.renameFolder') },
          { key: 'deleteFolder', label: t('docsCenter.deleteFolder'), danger: true },
        ], onClick: ({ key }) => open(key === 'rename' ? 'rename' : 'deleteFolder') }}>
          <Button disabled={!admin || busy || !folder} type="text" icon={<EllipsisOutlined />} aria-label={t('docsCenter.folderActions')} />
        </Dropdown>
      </div>
      <Tree blockNode showIcon defaultExpandedKeys={[rootDirectory]} selectedKeys={[folder || rootDirectory]} onSelect={keys => {
        const key = String(keys[0] ?? rootDirectory);
        setFolder(key === rootDirectory ? '' : key);
        resetPage();
      }} treeData={[{ key: rootDirectory, title: t('docsCenter.all'), icon: <FolderOpenOutlined />, children: directoryTree(null) }]} />
    </aside>
    <section className="kdoc-surface kdoc-files" aria-label={t('文档中心')}>
      <div className="kdoc-breadcrumb"><FolderOpenOutlined /> {folderName}</div>
      <input ref={uploadInput} type="file" multiple hidden disabled={!admin || busy}
        accept={capabilities.data && !capabilities.data.external_parser ? capabilities.data.local_formats.map(extension => '.' + extension.replace(/^\./, '')).join(',') : undefined}
        onChange={event => {
          const chosen = Array.from(event.currentTarget.files ?? []);
          event.currentTarget.value = '';
          void uploadFiles(chosen);
        }} />
      <div className="kdoc-tools">
        <Button type="primary" disabled={!admin || busy} icon={<CloudUploadOutlined />} onClick={() => uploadInput.current?.click()}>{t('docsCenter.upload')}</Button>
        <Button disabled={!admin || busy} icon={<FolderOutlined />} onClick={() => open('new')}>{t('docsCenter.newFolder')}</Button>
        <Button icon={<LinkOutlined />} disabled={!admin || busy || !selection.length || selection.some(file => file.processing !== 'ready')} onClick={() => open('existing')}>{t('docsCenter.link')}</Button>
        <Button icon={<FolderOpenOutlined />} disabled={!admin || busy || !selection.length} onClick={() => open('move')}>{t('docsCenter.move')}</Button>
        <Button icon={<DeleteOutlined />} disabled={!admin || busy || !selection.length || selection.some(file => file.library_count > 0)} onClick={() => open('delete')}>{t('删除')}</Button>
        <div className="kdoc-search">
          <SearchField allowClear placeholder={t('docsCenter.search')} aria-label={t('docsCenter.search')} value={query} onChange={event => { setQuery(event.target.value); resetPage(); }} />
          <Dropdown menu={{ selectable: true, selectedKeys: [reference], onClick: ({ key }) => { setReference(key); resetPage(); }, items: [
            { key: 'all', label: t('全部') }, { key: 'used', label: t('docsCenter.used') }, { key: 'unused', label: t('docsCenter.unused') },
          ] }}><Button icon={<FilterOutlined />} aria-label={t('docsCenter.references')} /></Dropdown>
        </div>
      </div>
      {(folders.error || documents.error || capabilities.error) && <Alert type="error" showIcon title={folders.error || documents.error || capabilities.error} action={<Button onClick={() => { folders.refresh(); documents.refresh(); capabilities.refresh(); }}>{t('重试')}</Button>} />}
      {feedback && <Alert type={feedback.error ? 'error' : 'info'} showIcon title={feedback.lines.join(' · ')} action={duplicateId && <Button onClick={() => setPreviewId(duplicateId)}>{t('查看详情')}</Button>} />}
      <Table<DocumentRow> size="small" loading={documents.loading} rowKey="id" dataSource={files} scroll={{ x: 840 }}
        rowSelection={admin ? { selectedRowKeys: selected, onChange: setSelected } : undefined}
        pagination={{ current: page, pageSize, total: documents.data?.total ?? 0, onChange: (next, limit) => { setPage(limit === pageSize ? next : 1); setPageSize(limit); setSelected([]); }, showSizeChanger: true, pageSizeOptions: [10, 20, 50], showTotal: total => t('docsCenter.total {{count}}', { count: total }) }}
        columns={[
          { title: t('文件名称'), dataIndex: 'filename', width: '28%', render: (name, file) => <button type="button" className="kdoc-filename" onClick={() => setPreviewId(file.id)}><span className="kdoc-file-icon" data-format={format(file)}><FileTextOutlined /></span>{name || file.title}</button> },
          { title: t('docsCenter.size'), render: (_, file) => size(file.file_size) },
          { title: t('类型'), render: (_, file) => format(file) },
          { title: t('更新时间'), render: (_, file) => dateTime(file.updated_at) },
          { title: t('状态'), render: (_, file) => <Tag color={file.processing === 'failed' ? 'error' : file.processing === 'ready' ? 'success' : 'processing'} title={file.error_code}>{t(states[file.processing] ?? file.processing)}</Tag> },
          { title: t('docsCenter.references'), render: (_, file) => <Tag color={file.library_count ? 'blue' : 'default'}>{file.library_count ? t('docsCenter.count {{count}}', { count: file.library_count }) : t('docsCenter.unused')}</Tag> },
          { title: t('操作'), render: (_, file) => <div className="kdoc-row-actions"><Button type="text" icon={<EyeOutlined />} aria-label={t('查看详情')} onClick={() => setPreviewId(file.id)} /><Button type="text" icon={<DownloadOutlined />} aria-label={t("docsCenter.download")} disabled={busy || !file.filename} onClick={() => void saveFile(file)} /><Dropdown menu={{ items: [
            { key: 'move', label: t('docsCenter.move'), disabled: !admin || busy }, { key: 'delete', label: t('删除'), danger: true, disabled: !admin || busy || file.library_count > 0 },
          ], onClick: ({ key }) => { setSelected([file.id]); open(key === 'move' ? 'move' : 'delete'); } }}><Button type="text" icon={<EllipsisOutlined />} aria-label={t('操作')} /></Dropdown></div> },
        ]} />
    </section>
    <Modal open={Boolean(previewId)} title={preview?.filename || preview?.title} footer={null} onCancel={() => setPreviewId(undefined)}>
      {preview && <p>{format(preview)} · {size(preview.file_size)} · {dateTime(preview.updated_at)}</p>}
      {detail.data?.libraries?.filter(item => item.enabled !== false).map(item => <div className="kdoc-breadcrumb" key={item.kb_id}>
        <Tag>{item.name}</Tag>
        {admin && previewId && preview?.processing === 'ready' && <Button type="link" disabled={busy} onClick={() => void run(async () => {
          await post(root + '/libraries/' + item.kb_id + '/documents/' + previewId + '/review');
          setFeedback({ error: false, lines: [t('docsCenter.reviewSubmitted')] });
        })}>{t('docsCenter.submitReview')}</Button>}
        {admin && previewId && <Popconfirm title={t('docsCenter.unlink')} onConfirm={() => unlink(item.kb_id, previewId)}>
          <Button type="link" disabled={busy}>{t('docsCenter.unlink')}</Button>
        </Popconfirm>}
      </div>)}
      {detail.data?.libraries?.some(item => item.enabled !== false) && feedback && <Alert type={feedback.error ? 'error' : 'info'} title={feedback.lines.join(' · ')} />}
      {detail.error && <Alert type="error" title={detail.error} />}
      {detail.data?.chunks?.slice(0, 5).map((chunk, index) => <p key={index} style={{ overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>{chunk.content}</p>)}
    </Modal>
    <Modal open={Boolean(dialog)} destroyOnHidden title={t(dialog === 'new' ? 'docsCenter.newFolder' : dialog === 'rename' ? 'docsCenter.renameFolder' : dialog === 'deleteFolder' ? 'docsCenter.deleteFolder' : dialog === 'move' ? 'docsCenter.move' : dialog === 'existing' ? 'docsCenter.link' : '删除')}
      onCancel={() => { if (!busy) setDialog(undefined); }} onOk={() => void confirm()} confirmLoading={busy} okButtonProps={{ danger: dialog === 'delete' || dialog === 'deleteFolder', disabled: dialog !== 'delete' && dialog !== 'deleteFolder' && !target.trim() }}>
      {(dialog === 'new' || dialog === 'rename') && <Input maxLength={100} value={target} aria-label={t('名称')} placeholder={t('名称')} onChange={event => setTarget(event.target.value)} />}
      {dialog === 'move' && <Select style={{ width: '100%' }} aria-label={t('docsCenter.directory')} options={folderOptions} value={target || undefined} onChange={setTarget} />}
      {dialog === 'existing' && <Select style={{ width: '100%' }} aria-label={t('知识库')} loading={libraries.loading} options={(libraries.data ?? []).filter(item => item.enabled).map(item => ({ value: item.id, label: item.name }))} value={target || undefined} onChange={setTarget} />}
      {dialog === 'existing' && libraries.error && <Alert type="error" title={libraries.error} />}
      {dialog === 'deleteFolder' && <p>{folderName}</p>}
      {(dialog === 'deleteFolder' || dialog === 'rename' || dialog === 'new') && feedback?.error && <Alert type="error" title={feedback.lines.join(' · ')} />}
      {dialog === 'delete' && <p>{t('docsCenter.remove {{count}}', { count: selected.length })}</p>}
    </Modal>
  </div>;
}
