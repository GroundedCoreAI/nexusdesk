import { useEffect, useImperativeHandle, useMemo, useRef, useState, type Ref } from 'react';
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { request, type RemoteFile } from '../../shared/api/client';
import { upload } from '../dispatch/Attachment';
import { fileAccept, formats } from '../dispatch/Delivery';
import t from './zh-CN.json';
import {
  KindBadge, attachmentSize, fileSize, fullDate, isPasted, kindOf, shortDate, since, useDebounced,
  type AttachmentEntry, type AttachmentList, type FileKind, type FileSource, type TimeRange,
} from './common';

export interface AttachmentsHandle {
  upload: () => void;
}

interface RequestState {
  q: string;
  status: string;
  page: number;
}

interface ClientFilters {
  kind: FileKind;
  source: FileSource;
  time: TimeRange;
}

interface FilePreview {
  loading?: boolean;
  error?: boolean;
  chunks?: { content: string }[];
  nextChunk?: number | null;
  start?: number;
}

const statusChip: Record<AttachmentEntry['status'], string> = {
  ready: 'ok', parsing: 'info', failed: 'warn',
};
const statusLabel: Record<AttachmentEntry['status'], string> = {
  ready: t.ready, parsing: t.parsing, failed: t.failed,
};

export function AttachmentsPanel({ ref, onCount, onUploading }: {
  ref?: Ref<AttachmentsHandle>;
  onCount: (label: string) => void;
  onUploading: (value: boolean) => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const q = useDebounced(query);
  const [requestState, setRequestState] = useState<RequestState>({ q: '', status: '', page: 0 });
  const [client, setClient] = useState<ClientFilters>({ kind: 'all', source: 'all', time: 'all' });
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<AttachmentList>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [actionError, setActionError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [uploading, setUploadingState] = useState(false);
  const [expanded, setExpanded] = useState('');
  const [previews, setPreviews] = useState<Record<string, FilePreview>>({});

  useImperativeHandle(ref, () => ({ upload: () => fileInput.current?.click() }));

  function setUploading(value: boolean) {
    setUploadingState(value);
    onUploading(value);
  }

  useEffect(() => {
    setRequestState(current => current.q === q ? current : { ...current, q, page: 0 });
  }, [q]);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      offset: String(requestState.page * attachmentSize),
      limit: String(attachmentSize),
    });
    if (requestState.q) params.set('q', requestState.q);
    if (requestState.status) params.set('status', requestState.status);
    setLoading(true);
    setError(false);
    setData(undefined);
    void request<AttachmentList>('/attachments?' + params, { signal: controller.signal }).then(result => {
      if (controller.signal.aborted) return;
      if (!result.items.length && requestState.page > 0) {
        setRequestState(current => ({ ...current, page: current.page - 1 }));
        return;
      }
      setData(result);
      setLoading(false);
    }).catch(() => {
      if (controller.signal.aborted) return;
      setError(true);
      setLoading(false);
    });
    return () => controller.abort();
  }, [requestState, revision]);

  // Poll files the backend is still parsing so the row chip settles without a manual refresh.
  useEffect(() => {
    const parsing = data?.items.filter(item => item.status === 'parsing') ?? [];
    if (!parsing.length) return;
    const controller = new AbortController();
    let timer = 0;
    async function poll() {
      let changed = false;
      for (const item of parsing) {
        try {
          const next = await request<RemoteFile>('/attachments/' + item.id, { signal: controller.signal });
          if (controller.signal.aborted) return;
          if (next.status !== 'parsing') {
            changed = true;
            setData(old => old && {
              ...old,
              items: old.items.map(row => row.id === next.id ? { ...row, ...next } : row),
            });
          }
        } catch {
          if (controller.signal.aborted) return;
        }
      }
      if (!controller.signal.aborted) timer = window.setTimeout(poll, changed ? 800 : 1200);
    }
    timer = window.setTimeout(poll, 800);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [data]);

  function changeRequest(patch: Partial<RequestState>) {
    setNotice('');
    setRequestState(current => ({ ...current, ...patch }));
  }

  function changeClient(patch: Partial<ClientFilters>) {
    setNotice('');
    setClient(current => ({ ...current, ...patch }));
    setRequestState(current => current.page === 0 ? current : { ...current, page: 0 });
  }

  const visible = useMemo(() => {
    const cutoff = since(client.time);
    return (data?.items ?? []).filter(file => {
      if (client.kind !== 'all' && kindOf(file.name) !== client.kind) return false;
      if (client.source === 'paste' && !isPasted(file.name)) return false;
      if (client.source === 'upload' && isPasted(file.name)) return false;
      if (cutoff && file.created_at < cutoff) return false;
      return true;
    });
  }, [data, client]);

  const badge = data
    ? String(requestState.page * attachmentSize + data.items.length) + (data.has_more ? '+' : '')
    : '';
  useEffect(() => {
    if (badge) onCount(badge);
  }, [badge, onCount]);

  async function addFiles(selected: File[]) {
    if (!selected.length) return;
    setNotice('');
    setActionError('');
    setUploading(true);
    let uploaded = 0;
    try {
      for (const file of selected) {
        const extension = file.name.includes('.')
          ? file.name.slice(file.name.lastIndexOf('.') + 1).toLowerCase() : '';
        if (!formats.has(extension) || file.name.length > 180 ||
            !/^[\p{L}\p{N}_ .()-]+\.[a-z0-9]+$/iu.test(file.name)) throw Error();
        await upload(file);
        uploaded++;
      }
      setNotice(t.uploaded.replace('{{count}}', String(uploaded)));
    } catch {
      setActionError(t.uploadError);
    } finally {
      setUploading(false);
      if (uploaded) setRevision(value => value + 1);
    }
  }

  async function download(file: AttachmentEntry) {
    setBusy(true);
    setActionError('');
    try {
      const link = document.createElement('a');
      link.href = URL.createObjectURL(await request<Blob>('/attachments/' + file.id + '/download'));
      link.download = file.name;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    } catch {
      setActionError(t.fileError);
    } finally {
      setBusy(false);
    }
  }

  async function preview(file: AttachmentEntry, start = 1) {
    setActionError('');
    setExpanded(file.id);
    setPreviews(current => ({ ...current, [file.id]: { loading: true } }));
    try {
      const page = await request<{ chunks: { content: string }[]; next_chunk: number | null }>(
        '/attachments/' + file.id + '/preview?start=' + start);
      setPreviews(current => ({
        ...current,
        [file.id]: { chunks: page.chunks, nextChunk: page.next_chunk, start },
      }));
    } catch {
      setPreviews(current => ({ ...current, [file.id]: { error: true } }));
    }
  }

  function togglePreview(file: AttachmentEntry) {
    if (file.status !== 'ready') return;
    if (expanded === file.id) {
      setExpanded('');
      return;
    }
    void preview(file, 1);
  }

  async function retry(file: AttachmentEntry) {
    setBusy(true);
    setNotice('');
    setActionError('');
    try {
      await request('/attachments/' + file.id + '/retry', { method: 'POST' });
      setData(old => old && {
        ...old,
        items: old.items.map(row => row.id === file.id ? { ...row, status: 'parsing', error: undefined } : row),
      });
    } catch {
      setActionError(t.fileError);
    } finally {
      setBusy(false);
    }
  }

  async function remove(file: AttachmentEntry) {
    if (!window.confirm(t.fileConfirm.replace('{{name}}', () => file.name))) return;
    setBusy(true);
    setNotice('');
    setActionError('');
    try {
      await request<void>('/attachments/' + file.id, { method: 'DELETE' });
      setNotice(t.fileDeleted);
      setRevision(value => value + 1);
    } catch {
      setActionError(t.fileError);
    } finally {
      setBusy(false);
    }
  }

  const filtered = !!requestState.q || !!requestState.status ||
    client.kind !== 'all' || client.source !== 'all' || client.time !== 'all';
  const empty = !!data && visible.length === 0;
  const emptyText = filtered ? t.noMatches : t.noFiles;

  return <div className="lib-attachments">
    <input ref={fileInput} type="file" hidden multiple accept={fileAccept}
      onChange={event => {
        const selected = Array.from(event.target.files ?? []);
        event.target.value = '';
        void addFiles(selected);
      }} />
    <div className="lib-filters">
      <label className="lib-search">
        <SearchOutlined aria-hidden="true" />
        <input type="search" maxLength={180} aria-label={t.searchFiles} placeholder={t.searchFiles}
          value={query} onChange={event => setQuery(event.target.value)} />
      </label>
      <select aria-label={t.typeLabel} value={client.kind} disabled={busy}
        onChange={event => changeClient({ kind: event.target.value as FileKind })}>
        <option value="all">{t.allTypes}</option>
        <option value="doc">{t.typeDoc}</option>
        <option value="sheet">{t.typeSheet}</option>
        <option value="slide">{t.typeSlide}</option>
        <option value="pdf">{t.typePdf}</option>
        <option value="image">{t.typeImage}</option>
        <option value="text">{t.typeText}</option>
      </select>
      <select aria-label={t.sourceLabel} value={client.source} disabled={busy}
        onChange={event => changeClient({ source: event.target.value as FileSource })}>
        <option value="all">{t.allSources}</option>
        <option value="upload">{t.sourceUpload}</option>
        <option value="paste">{t.sourcePaste}</option>
      </select>
      <select aria-label={t.statusLabel} value={requestState.status} disabled={busy}
        onChange={event => changeRequest({ status: event.target.value, page: 0 })}>
        <option value="">{t.allStatuses}</option>
        <option value="ready">{t.ready}</option>
        <option value="parsing">{t.parsing}</option>
        <option value="failed">{t.failed}</option>
      </select>
      <select aria-label={t.timeLabel} value={client.time} disabled={busy}
        onChange={event => changeClient({ time: event.target.value as TimeRange })}>
        <option value="all">{t.allTime}</option>
        <option value="7">{t.last7}</option>
        <option value="30">{t.last30}</option>
      </select>
      <button type="button" disabled={busy} onClick={() => { setNotice(''); setRevision(value => value + 1); }}>
        <ReloadOutlined aria-hidden="true" />{t.refresh}
      </button>
    </div>
    {error && <p role="alert" className="lib-alert">{t.loadError}
      <button type="button" onClick={() => setRevision(value => value + 1)}>{t.retry}</button></p>}
    {actionError && <p role="alert" className="lib-alert">{actionError}</p>}
    <div role="status" className="lib-status">{notice || (loading && !data && !error ? t.loading : '')}</div>
    {!error && empty && <p className="lib-empty">{emptyText}</p>}
    {!error && visible.map(file => <article className="lib-row" key={file.id}>
      <KindBadge kind={kindOf(file.name)} />
      <div className="lib-main">
        <strong className="lib-name" title={file.name}>{file.name}</strong>
        <p className="lib-meta">
          {(file.artifact ? t.artifactVersion.replace('{{version}}',String(file.artifact.version)) : isPasted(file.name) ? t.sourcePaste : t.sourceUpload)} · {fileSize(file.size_bytes)} · {shortDate(file.created_at)}
        </p>
      </div>
      <span className={'lib-chip ' + statusChip[file.status]}>{statusLabel[file.status]}</span>
      <div className="lib-actions">
        {file.status === 'failed'
          ? <button type="button" disabled={busy} onClick={() => void retry(file)}>{t.retryParse}</button>
          : <button type="button" disabled={busy || file.status !== 'ready'}
              onClick={() => togglePreview(file)}>{expanded === file.id ? t.hidePreview : t.preview}</button>}
        {file.status === 'ready' && <button type="button" disabled={busy}
          onClick={() => void download(file)}>{t.download}</button>}
        <button type="button" className="danger" disabled={busy}
          onClick={() => void remove(file)}>{t.delete}</button>
      </div>
      {expanded === file.id && file.status === 'ready' && <div className="lib-preview">
        {previews[file.id]?.error
          ? <p role="alert" className="lib-alert">{t.fileError}</p>
          : !previews[file.id] || previews[file.id].loading
            ? <p>{t.loading}</p>
            : <div className="ws-text">{previews[file.id].chunks?.map(chunk => chunk.content).join('') || t.emptyOutput}</div>}
        <div className="lib-preview-foot">
          <small>{file.expires_at ? `${t.expires} ${fullDate(file.expires_at)}` : t.permanent}</small>
          {(previews[file.id]?.start ?? 1) > 1 && <button type="button" disabled={busy}
            onClick={() => void preview(file, Math.max(1, (previews[file.id]?.start ?? 1) - 3))}>{t.previousChunk}</button>}
          {!!previews[file.id]?.nextChunk && <button type="button" disabled={busy}
            onClick={() => void preview(file, previews[file.id]?.nextChunk ?? 1)}>{t.nextChunk}</button>}
        </div>
      </div>}
    </article>)}
    {!error && data && data.items.length > 0 && <div className="lib-foot">
      <span>{t.total} {requestState.page * attachmentSize + data.items.length}{data.has_more ? '+' : ''} {t.fileUnit} · {t.footerNote}</span>
      <div className="lib-pages">
        <button type="button" disabled={!requestState.page || busy}
          onClick={() => { setExpanded(''); changeRequest({ page: requestState.page - 1 }); }}>{t.previous}</button>
        <span>{t.page.replace('{{page}}', String(requestState.page + 1))}</span>
        <button type="button" disabled={!data.has_more || busy}
          onClick={() => { setExpanded(''); changeRequest({ page: requestState.page + 1 }); }}>{t.next}</button>
      </div>
    </div>}
  </div>;
}
