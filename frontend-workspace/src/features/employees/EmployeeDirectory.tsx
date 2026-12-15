import { useEffect, useRef, useState } from 'react';
import { RobotOutlined, SafetyCertificateOutlined, SearchOutlined, UserOutlined } from '@ant-design/icons';
import {
  request, agentCatalog, conversationHistory, createConversation, sendMessage, storedConversation,
  storeConversation, streamRunEvents, type Agent, type AgentPage, type HistoryItem,
} from '../../shared/api/client';
import { Materials, withFiles, type Material } from '../dispatch/Delivery';
import { Answer, ReviewActions } from './ConversationTools';
import copy from './zh-CN.json';
import './employee-directory.css';

function EmployeeCard({ agent, onSelect, readOnly }: { readOnly: boolean; agent: Agent; onSelect: (agent: Agent) => void }) {
  const profile = useRef<HTMLDialogElement>(null);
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
    <dialog ref={profile} aria-label={copy.info}>
      <h2>{agent.name}</h2>
      <p>{[agent.profile?.department_name,agent.profile?.job_title].filter(Boolean).join(' · ')}</p>
      <h3>{copy.skills}</h3><p>{agent.profile?.job_description || description}</p>
      <p>{agent.tags?.join(' · ')}</p>
      <p>{copy.materials}</p>
      <div className="actions">
        <button onClick={()=>profile.current?.close()}>{copy.close}</button>
        <button className="primary" disabled={disabled || readOnly} onClick={()=>onSelect(agent)}>{copy.startChat}</button>
      </div>
    </dialog>
    <footer>
      <span className={disabled ? 'employee-card-status is-disabled' : 'employee-card-status'}>{status}</span>
      <button onClick={()=>profile.current?.showModal()}>{copy.info}</button>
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

export function EmployeeChat({ agentId, agent, initialFiles, onBack, onConsumed, initialDraft = '' }: { onConsumed: () => void; initialDraft?: string; agentId: string; agent?: Agent; initialFiles: Material[]; onBack: () => void }) {
  const [conversation, setConversation] = useState(() => {
    const previous = storedConversation(agentId);
    return previous?.agentId === agentId ? previous : null;
  });
  const name = agent?.name || conversation?.agentName || copy.employee;
  const [draft, setDraft] = useState(initialDraft);
  const [files,setFiles] = useState(initialFiles);
  const [reading,setReading] = useState(false);
  const [stage,setStage] = useState('');
  const [run,setRun] = useState('');
  const [stopping,setStopping] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const used = Array.from(withFiles(draft,files)).length;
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
  useEffect(() => {
    if (follow.current && (busy || messages.length)) bottom.current?.scrollIntoView({block:'nearest'});
  },[answer,pending,busy,messages]);

  async function stop() {
    if (!run || stopping) return;
    setStopping(true);
    try { await request('/runs/'+run+'/cancel',{method:'POST'}); }
    catch { setStopping(false); setError(copy.stopError); }
  }

  function startNew() {
    if (busy) return;
    stream.current?.abort();
    stream.current = null;
    storeConversation(null, agentId);
    setConversation(null);
    setFiles([]);
    onConsumed();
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

  async function submit(retry?:string) {
    const content = retry ?? withFiles(draft,files);
    if (reading || (!retry && (!draft.trim() || used>8000))) return;
    if (!content || stream.current || loading) return;
    const controller = new AbortController();
    stream.current = controller;
    follow.current=true;
    setStage(copy.waiting);
    setStopping(false);
    setBusy(true);
    setError('');
    setAnswer('');
    let current = conversation;
    let attempted = false;
    let completedRun: string | undefined;
    let received = '';
    let shown = '';
    let queue: string[] = [];
    let timer: number | undefined;
    function enqueue(text: string) {
      received += text;
      queue = queue.concat(Array.from(text));
      if (timer !== undefined || !queue.length) return;
      timer = window.setInterval(() => {
        if (!controller.signal.aborted) {
          shown += queue.splice(0, Math.ceil(queue.length / 35)).join('');
          setAnswer(shown);
        }
        if (!queue.length || controller.signal.aborted) {
          window.clearInterval(timer);
          timer = undefined;
        }
      }, 20);
    }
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
      if (result.rejected) {
        setError(copy.failedSend);
        return;
      }
      if (!retry) {
        setDraft('');
        setFiles([]);
        onConsumed();
      }
      if (result.run) {
        setRun(result.run.id);
        let completed = false;
        let cancelled = false;
        await streamRunEvents(result.run.id, 0, controller.signal, event => {
          const label = copy.stage[event.type as keyof typeof copy.stage];
          if (typeof label === 'string') setStage(label);
          if (event.type === 'run.cancelled') cancelled=true;
          if (event.type === 'model.delta' && typeof event.data.text === 'string') {
            enqueue(event.data.text);
          }
          if (event.type === 'run.completed') completed = true;
        });
        setRun('');
        if (cancelled) setError(copy.cancelled);
        else if (completed) completedRun = result.run.id;
        else setError(copy.runError);
      }
    } catch {
      if (!controller.signal.aborted) setError(attempted ? copy.sendError : copy.createError);
    } finally {
      if (!controller.signal.aborted) {
        if (current && attempted) {
          try {
            const history = await conversationHistory(current.id);
            if (controller.signal.aborted) return;
            const reply = completedRun && history.items.find(item =>
              item.run_id === completedRun && item.role === 'assistant');
            // CLI runs can finish without transient deltas. Only animate this run.
            if (reply && reply.content.startsWith(received)) {
              enqueue(reply.content.slice(received.length));
            }
            while (timer !== undefined && !controller.signal.aborted) {
              await new Promise(resolve => window.setTimeout(resolve, 25));
            }
            if (controller.signal.aborted) return;
            setMessages(history.items);
            setHasMore(history.has_more);
            setAnswer('');
            setPending('');
          } catch {
            if (!controller.signal.aborted) setError(copy.historyError);
          }
        }
        if (!controller.signal.aborted) {
          setRun('');
          setBusy(false);
        }
      }
      stream.current = null;
    }
  }

  return <section className="conversation">
    <header><button type="button" onClick={onBack}>{copy.back}</button><h1>{name}</h1>
      <button type="button" className="new-chat" onClick={startNew} disabled={reading || loading || busy || (!conversation && messages.length === 0)}>
        {copy.newChat}
      </button>
    </header>
    <div className="messages" onScroll={e=>{
      const el=e.currentTarget;
      follow.current=el.scrollHeight-el.scrollTop-el.clientHeight<65;
    }}>
      {!loading && !pending && messages.length===0 && <section className="welcome-agent">
        <span className="avatar"><RobotOutlined/></span>
        <h2>{agent?.profile?.job_title || name}</h2>
        {(agent?.profile?.job_description || agent?.description) &&
          <p><strong>{copy.skills} · </strong>{agent?.profile?.job_description || agent?.description}</p>}
        <p>{copy.materials}</p>
        <div className="actions">{copy.labels.map((label,i)=>
          <button key={label} onClick={()=>setDraft(value=>copy.prompts[i]+value)}>{label}</button>)}</div>
      </section>}
      {hasMore && <button disabled={busy || loading} onClick={()=>{follow.current=false;void earlier();}}>{copy.earlier}</button>}
      {loading && <p role="status">{copy.loading}</p>}
      {messages.map(message => <div className="message" key={message.id}>
        <span className="avatar">{message.role==='user'? <UserOutlined/>:<RobotOutlined/>}</span>
        <div><strong>{message.role === 'user' ? copy.you : name}</strong>
          {message.created_at && <time>{new Date(message.created_at).toLocaleString()}</time>}
          {message.role==='assistant' ? <Answer text={message.content}/> :
            <p style={{whiteSpace:'pre-wrap'}}>{message.content}</p>}</div>
      </div>)}
      {!busy && !loading && !draft && !files.length && messages.at(-1)?.role==='assistant' &&
        messages.at(-2)?.role==='user' && <button className="retry-answer" onClick={()=>{
          if (window.confirm(copy.retryConfirm)) void submit(messages.at(-2)?.content);
        }}>{copy.retryAnswer}</button>}
      {pending && <p className="pending">{pending}</p>}
      {answer && <div className="message">
        <span className="avatar"><RobotOutlined /></span>
        <div><strong>{name}</strong><p className="typing">{answer}</p></div>
      </div>}
      {busy && <small role="status">{stage}</small>}
      {!busy && conversation && <ReviewActions id={conversation.id}/>}
      {error && <p role="alert">{error}</p>}
      <div ref={bottom}/>
    </div>
    <form className="composer" onSubmit={event => { event.preventDefault(); void submit(); }}>
      <textarea aria-label={copy.message} placeholder={copy.message} maxLength={8000} disabled={busy}
        value={draft} onChange={event => setDraft(event.target.value)} />
      {!busy && <Materials files={files} change={setFiles} reading={reading} setReading={setReading}/>}
      {used>8000 && <p role="alert">{copy.overflow}</p>}
      <div className="composer-tools"><small>{used} / 8000</small>
        {run ? <button type="button" className="send" disabled={stopping} onClick={()=>void stop()}>{copy.stop}</button>
          : <button className="primary send" disabled={busy || reading || loading || used>8000 || !draft.trim()}>{copy.send}</button>}
      </div>
    </form>
  </section>;
}
