import { useEffect, useRef, useState } from 'react';
import { RobotOutlined, SafetyCertificateOutlined, SearchOutlined, UserOutlined } from '@ant-design/icons';
import {
  agentCatalog, conversationHistory, createConversation, sendMessage, storedConversation,
  storeConversation, streamRunEvents, type Agent, type AgentPage, type HistoryItem,
} from '../../shared/api/client';
import copy from './zh-CN.json';
import './employee-directory.css';

function EmployeeCard({ agent, onSelect, readOnly }: { readOnly: boolean; agent: Agent; onSelect: (agent: Agent) => void }) {
  const disabled = agent.work_enabled === false;
  const status = disabled ? copy.disabled : agent.profile?.work_status === 'working' ? copy.working : copy.available;
  const description = agent.description || agent.profile?.job_description;
  const Icon = /法务|合规/.test(agent.name + (agent.profile?.job_title || '')) ? SafetyCertificateOutlined : RobotOutlined;

  return <article className="panel person employee-card">
    <span className="avatar" aria-hidden="true"><Icon /></span>
    <div className="employee-card-copy">
      <h2 className="heading" title={agent.name}>{agent.name}</h2>
      {description && <p title={description}>{description}</p>}
    </div>
    <footer>
      <span className={disabled ? 'employee-card-status is-disabled' : 'employee-card-status'}>{status}</span>
      <button className="primary" disabled={disabled || readOnly} onClick={() => onSelect(agent)}>{copy.startWork}</button>
    </footer>
  </article>;
}

export function EmployeeDirectory({ onSelect, readOnly }: { readOnly: boolean; onSelect: (agent: Agent) => void }) {
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<AgentPage>();
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    setResult(undefined);
    setError(false);
    const timer = window.setTimeout(() => {
      void agentCatalog(query, page).then(
        value => { if (active) setResult(value); },
        () => { if (active) setError(true); },
      );
    }, 200);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [query, page, revision]);

  return <>
    <div className="filters"><label><SearchOutlined />
      <input aria-label={copy.search} placeholder={copy.search} value={query}
        onChange={event => { setQuery(event.target.value); setPage(1); }} />
    </label></div>
    {error && <p role="alert">{copy.catalogError} <button onClick={() => setRevision(value => value + 1)}>{copy.retry}</button></p>}
    {!result && !error && <p role="status">{copy.loading}</p>}
    {result?.items.length === 0 && <p>{copy.empty}</p>}
    <div className="cards">
      {result?.items.map(agent => <EmployeeCard key={agent.id} agent={agent} onSelect={onSelect} readOnly={readOnly} />)}
    </div>
    {result && result.total > result.page_size && <div className="actions">
      <button disabled={page <= 1} onClick={() => setPage(value => value - 1)}>{copy.previous}</button>
      <span>{page} / {Math.ceil(result.total / result.page_size)}</span>
      <button disabled={page * result.page_size >= result.total} onClick={() => setPage(value => value + 1)}>{copy.next}</button>
    </div>}
  </>;
}

export function EmployeeChat({ agentId, agentName, onBack, onConsumed, initialDraft = '' }: { onConsumed: () => void; initialDraft?: string; agentId: string; agentName?: string; onBack: () => void }) {
  const [conversation, setConversation] = useState(() => {
    const previous = storedConversation(agentId);
    return previous?.agentId === agentId ? previous : null;
  });
  const name = agentName || conversation?.agentName || copy.employee;
  const [draft, setDraft] = useState(initialDraft);
  const [messages, setMessages] = useState<HistoryItem[]>([]);
  const [hasMore,setHasMore] = useState(false);
  const [pending, setPending] = useState('');
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(Boolean(conversation));
  const [error, setError] = useState('');
  const stream = useRef<AbortController | null>(null);

  useEffect(() => {
    const previous = storedConversation(agentId);
    if (previous?.agentId !== agentId) return;
    let active = true;
    void conversationHistory(previous.id).then(
      history => { if (active) {setMessages(history.items);setHasMore(history.has_more);} },
      () => { if (active) setError(copy.historyError); },
    ).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [agentId]);

  useEffect(() => () => stream.current?.abort(), []);

  /**
   * Starts a fresh conversation. The stored conversation is what makes a revisit
   * resume the previous thread, so it must be cleared here — otherwise the next
   * send would keep appending to the old thread (and its original source).
   */
  function startNew() {
    if (busy) return;
    stream.current?.abort();
    stream.current = null;
    storeConversation(null, agentId);
    setConversation(null);
    setHasMore(false);
    setMessages([]);
    setPending('');
    setAnswer('');
    setError('');
    setDraft('');
    setLoading(false);
  }

  async function earlier() {
    if (!conversation || !messages.length || loading || busy) return;
    setLoading(true);
    setError('');
    try {
      const page = await conversationHistory(conversation.id,50,messages[0].seq);
      setMessages(current => [...page.items,...current]);
      setHasMore(page.has_more);
    } catch {
      setError(copy.historyError);
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    const content = draft.trim();
    if (!content || stream.current || loading) return;
    const controller = new AbortController();
    stream.current = controller;
    setBusy(true);
    setError('');
    setAnswer('');
    let current = conversation;
    let attempted = false;
    try {
      if (!current) {
        const created = await createConversation(agentId);
        if (controller.signal.aborted) return;
        current = { id: created.id, agentId, agentName: name };
        setConversation(current);
        storeConversation(current);
      }
      attempted = true;
      setPending(content);
      const result = await sendMessage(current.id, content);
      if (controller.signal.aborted) return;
      setDraft('');
      onConsumed();
      if (result.run) {
        let completed = false;
        await streamRunEvents(result.run.id, 0, controller.signal, event => {
          if (event.type === 'model.delta' && typeof event.data.text === 'string') {
            const text = event.data.text;
            setAnswer(previous => previous + text);
          }
          if (event.type === 'run.completed') completed = true;
        });
        if (!completed) setError(copy.runError);
      }
    } catch {
      if (!controller.signal.aborted) setError(attempted ? copy.sendError : copy.createError);
    } finally {
      if (!controller.signal.aborted) {
        if (current && attempted) {
          try {
            const history = await conversationHistory(current.id);
            if (controller.signal.aborted) return;
            setMessages(history.items);
            setHasMore(history.has_more);
            setAnswer('');
            setPending('');
          } catch {
            if (!controller.signal.aborted) setError(copy.historyError);
          }
        }
        if (!controller.signal.aborted) setBusy(false);
      }
      stream.current = null;
    }
  }

  return <section className="conversation">
    <header><button type="button" onClick={onBack}>{copy.back}</button><h1>{name}</h1>
      <button type="button" className="new-chat" onClick={startNew} disabled={loading || busy || (!conversation && messages.length === 0)}>
        {copy.newChat}
      </button>
    </header>
    <div className="messages" aria-live="polite">
      {hasMore && <button disabled={busy || loading} onClick={()=>void earlier()}>{copy.earlier}</button>}
      {loading && <p role="status">{copy.loading}</p>}
      {messages.map(message => <div className="message" key={message.id}>
        <span className="avatar"><UserOutlined /></span>
        <div><strong>{message.role === 'user' ? copy.you : name}</strong>
          <p style={{ whiteSpace: 'pre-wrap' }}>{message.content}</p></div>
      </div>)}
      {pending && <p>{pending}</p>}
      {answer && <p>{answer}</p>}
      {busy && !answer && <p role="status">{copy.waiting}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
    <form className="composer" onSubmit={event => { event.preventDefault(); void submit(); }}>
      <textarea aria-label={copy.message} placeholder={copy.message} maxLength={8000}
        value={draft} onChange={event => setDraft(event.target.value)} />
      <div className="composer-tools"><button className="primary send" disabled={busy || loading || !draft.trim()}>{copy.send}</button></div>
    </form>
  </section>;
}
