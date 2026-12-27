import { useEffect, useMemo, useRef, useState } from 'react';
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { request, storeConversation } from '../../shared/api/client';
import { saveText, type Delivery, type WorkTask } from '../dispatch/Delivery';
import { taskUrl } from '../dispatch/api';
import dispatchCopy from '../dispatch/zh-CN.json';
import t from './zh-CN.json';
import {
  pageSize, shortDate, since, textFileName, useDebounced,
  type LinkItem, type LinkList, type ResultSource, type TaskList, type TaskSummary, type TimeRange,
} from './common';

interface ResultRow {
  key: string;
  kind: 'task' | 'chat';
  title: string;
  agent: string;
  origin: string;
  at: string;
  status: string | null;
  delivery?: Delivery;
  task?: TaskSummary;
  link?: LinkItem;
}

interface Filters {
  q: string;
  source: ResultSource;
  status: string;
  time: TimeRange;
}

interface PreviewState {
  loading?: boolean;
  error?: boolean;
  text?: string;
}

export function ResultsPanel({ onCount, open }: {
  onCount: (label: string) => void;
  open: (path: string) => void;
}) {
  const [query, setQuery] = useState('');
  const q = useDebounced(query);
  const [filters, setFilters] = useState<Filters>({ q: '', source: 'all', status: '', time: 'all' });
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [tasks, setTasks] = useState<TaskList>();
  const [links, setLinks] = useState<LinkList>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [actionError, setActionError] = useState('');
  const [expanded, setExpanded] = useState('');
  const [previews, setPreviews] = useState<Record<string, PreviewState>>({});
  const previewsRef = useRef(previews);
  const mounted = useRef(true);
  useEffect(() => { previewsRef.current = previews; }, [previews]);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    setFilters(current => current.q === q ? current : { ...current, q });
    setPage(1);
  }, [q]);

  function changeFilters(patch: Partial<Filters>) {
    setFilters(current => ({ ...current, ...patch }));
    setPage(1);
    setExpanded('');
  }

  useEffect(() => {
    const controller = new AbortController();
    const showTasks = filters.source !== 'chat';
    const showLinks = filters.source !== 'task' && !filters.status;
    const params = new URLSearchParams({ status: 'completed', size: String(pageSize), page: String(page) });
    if (filters.q) params.set('q', filters.q);
    if (filters.status) params.set('delivery', filters.status);
    const start = since(filters.time);
    if (start) params.set('start', start);
    setLoading(true);
    setError(false);
    setTasks(undefined);
    setLinks(undefined);
    const taskRequest = showTasks
      ? request<TaskList>('/team-tasks?' + params, { signal: controller.signal })
      : Promise.resolve(undefined);
    const linkRequest = showLinks
      ? request<LinkList>('/workspace-links?role=assistant&page=' + page, { signal: controller.signal })
      : Promise.resolve(undefined);
    Promise.all([taskRequest, linkRequest]).then(([taskData, linkData]) => {
      if (controller.signal.aborted) return;
      setTasks(taskData);
      setLinks(linkData);
      setLoading(false);
    }).catch(() => {
      if (controller.signal.aborted) return;
      setError(true);
      setLoading(false);
    });
    return () => controller.abort();
  }, [filters, page, revision]);

  const rows = useMemo<ResultRow[]>(() => {
    const keyword = filters.q.trim().toLowerCase();
    const cutoff = since(filters.time);
    const list: ResultRow[] = [];
    for (const task of tasks?.items ?? []) {
      if (!task.mine) continue;
      list.push({
        key: 'task:' + task.team_id + ':' + task.id,
        kind: 'task',
        title: task.preview || task.team_name,
        agent: task.agent_name,
        origin: task.team_name,
        at: task.created_at,
        status: task.status,
        delivery: task.delivery,
        task,
      });
    }
    for (const link of links?.items ?? []) {
      if (keyword && !link.content.toLowerCase().includes(keyword) &&
          !link.agent_name.toLowerCase().includes(keyword)) continue;
      if (cutoff && link.saved_at < cutoff) continue;
      const line = link.content.split('\n').map(part => part.trim()).find(Boolean) || t.untitled;
      list.push({
        key: 'chat:' + link.id,
        kind: 'chat',
        title: line.replace(/^#+\s*/, ''),
        agent: link.agent_name,
        origin: t.sourceChat,
        at: link.saved_at,
        status: link.status,
        link,
      });
    }
    return list.sort((left, right) => right.at.localeCompare(left.at));
  }, [tasks, links, filters.q, filters.time]);

  const badge = page === 1 && (tasks || links)
    ? String((tasks?.total ?? 0) + (links?.items.length ?? 0)) + (links?.has_more ? '+' : '')
    : '';
  useEffect(() => {
    if (badge) onCount(badge);
  }, [badge, onCount]);

  function togglePreview(row: ResultRow) {
    setActionError('');
    if (expanded === row.key) {
      setExpanded('');
      return;
    }
    setExpanded(row.key);
    if (row.kind !== 'task' || previewsRef.current[row.key]?.text !== undefined) return;
    setPreviews(current => ({ ...current, [row.key]: { loading: true } }));
    const task = row.task!;
    void request<WorkTask>('/ai-teams/' + task.team_id + '/tasks/' + task.id).then(result => {
      if (!mounted.current) return;
      setPreviews(current => ({ ...current, [row.key]: { text: result.output || '' } }));
    }).catch(() => {
      if (!mounted.current) return;
      setPreviews(current => ({ ...current, [row.key]: { error: true } }));
    });
  }

  async function download(row: ResultRow) {
    setActionError('');
    try {
      if (row.kind === 'chat') {
        saveText(textFileName(row.title), row.link!.content);
        return;
      }
      const task = row.task!;
      let text = previewsRef.current[row.key]?.text;
      if (text === undefined) {
        const detail = await request<WorkTask>('/ai-teams/' + task.team_id + '/tasks/' + task.id);
        text = detail.output || '';
        if (mounted.current) {
          setPreviews(current => ({ ...current, [row.key]: { text } }));
        }
      }
      saveText(task.id + '.txt', text);
    } catch {
      if (mounted.current) setActionError(t.downloadError);
    }
  }

  function openSource(link: LinkItem) {
    storeConversation({ id: link.conversation_id, agentId: link.agent_id, agentName: link.agent_name });
    open('employee-chat/' + link.agent_id);
  }

  function chip(row: ResultRow) {
    if (row.kind === 'chat') return <span className="lib-chip info">{t.fromChat}</span>;
    if (!row.delivery) return <span className="lib-chip ok">{dispatchCopy.statuses.completed}</span>;
    const tone = row.delivery === 'accepted' ? 'ok'
      : row.delivery === 'returned' ? 'warn'
      : row.delivery === 'revised' ? 'info' : 'warn';
    return <span className={'lib-chip ' + tone}>{dispatchCopy.delivery[row.delivery]}</span>;
  }

  const summary: string[] = [];
  if (tasks) summary.push(`${tasks.total ?? tasks.items.length} ${t.resultCount}`);
  if (links) summary.push(`${links.items.length}${links.has_more ? '+' : ''} ${t.chatCount}`);
  const hasMore = (tasks ? page * pageSize < (tasks.total ?? 0) : false) || !!links?.has_more;
  const filtered = !!filters.q || !!filters.status || filters.time !== 'all';
  const showEmpty = !error && !loading && rows.length === 0;

  return <div className="lib-results">
    <div className="lib-filters">
      <label className="lib-search">
        <SearchOutlined aria-hidden="true" />
        <input type="search" maxLength={180} aria-label={t.search} placeholder={t.search}
          value={query} onChange={event => setQuery(event.target.value)} />
      </label>
      <select aria-label={t.sourceLabel} value={filters.source}
        onChange={event => {
          const source = event.target.value as ResultSource;
          changeFilters({ source, ...(source === 'chat' ? { status: '' } : {}) });
        }}>
        <option value="all">{t.allSources}</option>
        <option value="task">{t.sourceTask}</option>
        <option value="chat">{t.sourceChat}</option>
      </select>
      {filters.source !== 'chat' && <select aria-label={t.deliveryLabel} value={filters.status}
        onChange={event => changeFilters({ status: event.target.value })}>
        <option value="">{t.allStatuses}</option>
        {Object.entries(dispatchCopy.delivery).map(([value, label]) =>
          <option key={value} value={value}>{label}</option>)}
      </select>}
      <select aria-label={t.timeLabel} value={filters.time}
        onChange={event => changeFilters({ time: event.target.value as TimeRange })}>
        <option value="all">{t.allTime}</option>
        <option value="7">{t.last7}</option>
        <option value="30">{t.last30}</option>
      </select>
      <button type="button" aria-label={t.refresh} title={t.refresh}
        onClick={() => { setActionError(''); setRevision(value => value + 1); }}>
        <ReloadOutlined aria-hidden="true" />
      </button>
    </div>
    {error && <p role="alert" className="lib-alert">{t.loadError}
      <button type="button" onClick={() => setRevision(value => value + 1)}>{t.retry}</button></p>}
    {actionError && <p role="alert" className="lib-alert">{actionError}</p>}
    {!error && (loading || rows.length > 0) && <div role="status" className="lib-status">
      {loading && !tasks && !links ? t.loading : ''}</div>}
    {showEmpty && <p className="lib-empty">{filtered ? t.noResultMatches : t.noResults}</p>}
    {!error && rows.map(row => <article className="lib-row" key={row.key}>
      <span className={'lib-kind ' + (row.kind === 'task' ? 'doc' : 'text')} aria-hidden="true">
        {row.kind === 'task' ? 'DOC' : 'TXT'}
      </span>
      <div className="lib-main">
        <strong className="lib-name" title={row.title}>{row.title}</strong>
        <p className="lib-meta">
          {row.kind === 'task'
            ? `${row.agent} · ${t.taskOrigin}「${row.origin}」· ${shortDate(row.at)}`
            : `${row.agent} · ${t.sourceChat} · ${shortDate(row.at)}`}
        </p>
      </div>
      {chip(row)}
      <div className="lib-actions">
        <button type="button" onClick={() => togglePreview(row)}>
          {expanded === row.key ? t.hidePreview : t.preview}
        </button>
        <button type="button" onClick={() => void download(row)}>{t.download}</button>
        {row.kind === 'task'
          ? <a href={taskUrl(row.task!.team_id, row.task!.id)}>{t.openTask}</a>
          : <button type="button" onClick={() => openSource(row.link!)}>{t.openChat}</button>}
      </div>
      {expanded === row.key && <div className="lib-preview">
        {row.kind === 'chat'
          ? <div className="ws-text">{row.link?.content || t.emptyOutput}</div>
          : previews[row.key]?.error
            ? <p role="alert" className="lib-alert">{t.previewError}</p>
            : previews[row.key]?.text !== undefined
              ? <div className="ws-text">{previews[row.key]!.text || t.emptyOutput}</div>
              : <p>{t.previewLoading}</p>}
      </div>}
    </article>)}
    {!error && rows.length > 0 && <div className="lib-foot">
      <span>{t.total} {summary.join(' · ')}</span>
      <div className="lib-pages">
        <button type="button" disabled={page <= 1} onClick={() => { setExpanded(''); setPage(page - 1); }}>{t.previous}</button>
        <span>{t.page.replace('{{page}}', String(page))}</span>
        <button type="button" disabled={!hasMore} onClick={() => { setExpanded(''); setPage(page + 1); }}>{t.next}</button>
      </div>
    </div>}
  </div>;
}
