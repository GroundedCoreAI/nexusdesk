import { useLayoutEffect, useEffect, useRef, useState } from 'react';
import { HistoryOutlined, RobotOutlined, SafetyCertificateOutlined, SearchOutlined, ArrowLeftOutlined, ArrowUpOutlined, ArrowDownOutlined, InfoCircleOutlined, CloseOutlined, PlusOutlined, PaperClipOutlined, FolderOpenOutlined } from '@ant-design/icons';
import {
  replaceFiles, type FileContext, ApiError, request, agentCatalog, conversationHistory, createConversation, sendMessage, storedConversation,
  storeConversation, streamRunEvents, type Agent, type AgentPage, type HistoryItem,
} from '../../shared/api/client';
import { EntityAvatar } from '../../shared/EntityAvatar';
import {Attachment,total,upload} from '../dispatch/Attachment';
import { ChatContent, attachmentIds, chatLimit, fileAccept, formats, useChatPaste, type Material } from '../dispatch/Delivery';
import { ComposerFiles } from '../dispatch/ComposerFiles';
import { FilePicker } from '../dispatch/FilePicker';
import attachCopy from '../dispatch/zh-CN.json';
import { Answer, ReviewActions } from './ConversationTools';
import { PendingControls } from './ExecutionControls';
import { ExecutionTrace } from './ExecutionTrace';
import traceCopy from './trace.zh-CN.json';
import { RunHistory, ExecutionSummary, LiveDuration } from './RunDetails';
import { WorkPanel, Timeline, SaveLink, DocumentCard, stepLabel, type Step } from './WorkPanel';
import copy from './zh-CN.json';
import './employee-directory.css';

function EmployeeCard({ agent, onSelect, readOnly }: { readOnly: boolean; agent: Agent; onSelect: (agent: Agent) => void }) {
  const profile = useRef<HTMLDialogElement>(null);
  const disabled = agent.work_enabled === false;
  const status = disabled ? copy.disabled : agent.profile?.work_status === 'working' ? copy.working : copy.available;
  const description = agent.description || agent.profile?.job_description;
  const Icon = /法务|合规/.test(agent.name + (agent.profile?.job_title || '')) ? SafetyCertificateOutlined : RobotOutlined;

  return <article className="panel person employee-card">
    <EntityAvatar className="avatar" url={agent.avatar_url} fallback={<Icon />} />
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

export function EmployeeChat({ canViewPrompt, assistantMode=false, autoSend=false, agentId, agent: selected, onUpdated, initialFiles, onBack, onConsumed, initialDraft = '' }: { canViewPrompt?:boolean; assistantMode?:boolean; autoSend?:boolean; onUpdated: () => void; onConsumed: () => void; initialDraft?: string; agentId: string; agent?: Agent; initialFiles: Material[]; onBack: () => void }) {
  const storageId = assistantMode ? 'assistant:'+agentId : agentId;
  const fresh = useRef(autoSend);
  const [conversation, setConversation] = useState(() => {
    const previous = fresh.current ? null : storedConversation(storageId);
    return previous?.agentId === agentId ? previous : null;
  });
  const [restored,setRestored] = useState<Agent>();
  const agent = selected ?? restored;
  const savedName = conversation?.agentName;
  useEffect(()=>{
    if (selected || !savedName) return;
    let active=true;
    void agentCatalog(savedName,1).then(page=>{
      if (active) setRestored(page.items.find(item=>item.id===agentId));
    }).catch(()=>{/* Keep the saved name when the catalog is unavailable. */});
    return ()=>{active=false;};
  },[selected,savedName,agentId]);
  const [wide,setWide]=useState(false);
  const [panel,setPanel]=useState<string | null>(null);
  const [latestRun,setLatestRun]=useState('');
  const [elapsed,setElapsed]=useState('');
  const [startedAt,setStartedAt]=useState(0);
  const readingPane = useRef<HTMLDivElement>(null);
  const anchor = useRef<{node:Element; offset:number} | null>(null);
  const [steps,setSteps]=useState<Step[]>([]);
  const details = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const [away,setAway] = useState(false);
  const name = agent?.name || conversation?.agentName || copy.employee;
  const [draft, setDraft] = useState(initialDraft);
  const topic = agent?.tags?.[0] || agent?.profile?.job_title || name;
  const shortcuts = [
    [copy.about,copy.aboutPrompt],
    [agent?.tags?.[0] || copy.plan,copy.topic.replace('{topic}',topic)],
    ...copy.labels.map((label,index)=>[label,copy.prompts[index]]),
  ];
  function insert(prompt:string) {
    setDraft(value=>prompt+value);
    input.current?.focus();
  }
  useEffect(()=>{
    const el=input.current;
    if (el) {
      el.style.height='auto';
      el.style.height=el.scrollHeight+'px';
    }
  },[draft]);
  const [files,setFiles] = useState(initialFiles);
  const [selection,setSelection]=useState<FileContext>();
  const activeFiles=selection?.items ?? [];
  const allFiles=[...activeFiles,...files.filter(f=>!activeFiles.some(item=>item.id===f.id))];
  async function removeReference(id?:string) {
    if(!conversation || !selection || reading || busy) return;
    setReading(true);
    setError('');
    try {
      const ids=id?activeFiles.filter(f=>f.id!==id).map(f=>f.id):[];
      setSelection(await replaceFiles(conversation.id,selection.revision,ids));
    } catch {setError(copy.contextError);}
    finally {setReading(false);}
  }
  const [reading,setReading] = useState(false);
  const [attachMenu,setAttachMenu] = useState(false);
  const [pickerOpen,setPickerOpen] = useState(false);
  const [attachError,setAttachError] = useState('');
  const attachRef = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const attachMounted = useRef(true);
  useEffect(()=>{
    attachMounted.current=true;
    return ()=>{attachMounted.current=false;};
  },[]);
  useEffect(()=>{
    if(!attachMenu) return;
    const anchor=attachRef.current;
    function onPointerDown(event:PointerEvent) {
      if(anchor && !anchor.contains(event.target as Node)) setAttachMenu(false);
    }
    function onKeyDown(event:KeyboardEvent) {
      if(event.key==='Escape') setAttachMenu(false);
    }
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return ()=>{
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  },[attachMenu]);
  async function addFiles(selected: File[]) {
    setReading(true);
    setAttachError('');
    try {
      const all = [...files];
      if (activeFiles.length + all.length + selected.length > 10 ||
          total(activeFiles) + total(all) + selected.reduce((n,file)=>n+file.size,0) > 100*1024**2) throw Error();
      for (const file of selected) {
        const extension = file.name.slice(file.name.lastIndexOf('.')+1).toLowerCase();
        if (!formats.has(extension)) { setAttachError(attachCopy.unsupportedFile); return; }
        if (!/^[\p{L}\p{N}_ .()-]+\.[a-z0-9]+$/iu.test(file.name) || file.name.length > 180) { setAttachError(attachCopy.invalidName); return; }
        if (all.some(item=>item.name.toLowerCase()===file.name.toLowerCase())) throw Error();
        const item = await upload(file);
        all.push(item);
        if (attachMounted.current) setFiles([...all]);
      }
    } catch {
      if (attachMounted.current) setAttachError(attachCopy.badChatFile);
    } finally {
      if (attachMounted.current) setReading(false);
    }
  }
  const [stage,setStage] = useState('');
  const [run,setRun] = useState('');
  const [stopping,setStopping] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const used = Array.from(draft).length;
  const limit = allFiles.length>10||total(allFiles)>100*1024**2?copy.contextLimit:chatLimit(draft,files);
  const paste = useChatPaste(files,setFiles,reading,setReading);
  const [messages, setMessages] = useState<HistoryItem[]>([]);
  const [hasMore,setHasMore] = useState(false);
  const [pending, setPending] = useState('');
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(Boolean(conversation));
  const [error, setError] = useState('');
  const stream = useRef<AbortController | null>(null);
  const [reconnect,setReconnect]=useState(0);

  useEffect(() => {
    const previous = fresh.current ? null : storedConversation(storageId);
    if (previous?.agentId !== agentId) return;
    const controller=new AbortController();
    const {signal}=controller;
    let timer:number|undefined;
    const cid=previous.id;
    async function readHistory() {
      const history=await conversationHistory(cid);
      if(signal.aborted) return;
      setSelection(history.attachment_context);
      setMessages(history.items);
      setHasMore(history.has_more);
      return history.items.at(-1);
    }
    // A reload loses the original event stream. Follow the persisted run only.
    async function followRun(id:string, resumed=false) {
      try {
        const row=await request<{id:string;status:string}>('/runs/'+encodeURIComponent(id),{
          signal,cache:'no-store',
        });
        if(signal.aborted) return;
        if(row.id!==id) throw new Error('run mismatch');
        if(row.status==='running' || row.status==='queued') {
          if(!resumed) {
            setStartedAt(performance.now());
            setLatestRun(id);
            setRun(id);
            setBusy(true);
            setStage(copy.runStates.running);
          }
          timer=window.setTimeout(()=>void followRun(id,true),2000);
          return;
        }
        if(row.status==='completed') await readHistory();
        else if(!signal.aborted) {
          setLatestRun(id);
          setError(row.status==='cancelled'?copy.cancelled:copy.runError);
        }
      } catch {
        if(!signal.aborted) setError(copy.historyError);
      }
      if(!signal.aborted) { setBusy(false);setRun('');setStopping(false); }
    }
    void readHistory().then(async last=>{
      if(!signal.aborted && last?.role==='user' && last.run_id) await followRun(last.run_id);
    }).catch(()=>{if(!signal.aborted) setError(copy.historyError);})
      .finally(()=>{if(!signal.aborted) setLoading(false);});
    return ()=>{controller.abort();window.clearTimeout(timer);};
  }, [agentId, storageId, reconnect]);

  useEffect(() => () => stream.current?.abort(), []);

  /**
   * Starts a fresh conversation. The stored conversation is what makes a revisit
   * resume the previous thread, so it must be cleared here — otherwise the next
   * send would keep appending to the old thread (and its original source).
   */
  useEffect(() => {
    if (follow.current && (busy || messages.length)) bottom.current?.scrollIntoView({block:'nearest'});
  },[answer,pending,busy,messages,steps]);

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
    storeConversation(null, storageId);
    setPanel(null);
    setLatestRun('');
    setElapsed('');
    setSteps([]);
    setAway(false);
    follow.current=true;
    setConversation(null);
    setSelection(undefined);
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
    const content = retry ?? draft.trim();
    const ids = retry ? [] : attachmentIds(files);
    if (reading || (!retry && (!draft.trim() || !!limit))) return;
    if (!content || busy || stream.current || loading) return;
    const controller = new AbortController();
    stream.current = controller;
    follow.current=true;
    setLatestRun('');
    setElapsed('');
    setSteps([]);
    setStage(copy.waiting);
    setStopping(false);
    setBusy(true);
    setError('');
    setAnswer('');
    let current = conversation;
    let attempted = false;
    let completedRun: string | undefined;
    let interrupted=false;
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
        const created = assistantMode
          ? await request<{id:string;agent_id:string}>('/conversations/assistant/sessions',{method:'POST'})
          : await createConversation(agentId);
        if (assistantMode && created.agent_id !== agentId) {
          setError(copy.assistantChanged);
          return;
        }
        if (controller.signal.aborted) return;
        current = { id: created.id, agentId, agentName: name };
        setConversation(current);
        storeConversation(current, storageId);
      }
      attempted = true;
      setPending(content);
      const result = await sendMessage(current.id, content, ids, selection?.revision);
      if (controller.signal.aborted) return;
      if (result.rejected) {
        setError(copy.failedSend);
        return;
      }
      if (!retry) {
        paste.clear();
        setDraft('');
        setFiles([]);
        onConsumed();
      }
      if (result.run) {
        setRun(result.run.id);
        setLatestRun(result.run.id);
        const started=performance.now();
        setStartedAt(started);
        let completed = false;
        let cancelled = false;
        let tooLarge = false;
        interrupted=true;
        await streamRunEvents(result.run.id, 0, controller.signal, event => {
          if(['run.completed','run.failed','run.cancelled'].includes(event.type)) interrupted=false;
          const data=event.data;
          const step:Step={
            type:event.type,
            name:typeof data.name==='string'?data.name:undefined,
            duration_ms:typeof data.duration_ms==='number'?data.duration_ms:undefined,
            progress:data.progress,
            context_budget:data.context_budget,
            total_tokens:typeof data.usage==='object' && data.usage && 'total_tokens' in data.usage
              ? data.usage.total_tokens : undefined,
            result_chars:typeof data.result_chars==='number'?data.result_chars:undefined,
            ok:typeof data.ok==='boolean'?data.ok:undefined,
          };
          const label=stepLabel(step);
          if (label) {
            const terminal=['run.completed','run.failed','run.cancelled'].includes(step.type);
            setStage(label);
            if (terminal) setElapsed(((performance.now()-started)/1000).toFixed(1)+' s');
            setSteps(previous=>[...previous.slice(-99),step]);
          }
          if (event.type==='run.failed' && data.error_code==='model_input_too_large') tooLarge=true;
          if (event.type === 'run.cancelled') cancelled=true;
          if (event.type === 'model.delta' && typeof event.data.text === 'string') {
            enqueue(event.data.text);
          }
          if (event.type === 'run.completed') completed = true;
        });
        setRun('');
        if (cancelled) setError(copy.cancelled);
        else if (completed) completedRun = result.run.id;
        else if (tooLarge) {
          setError(copy.modelLimit);
          if (!retry) { setDraft(draft); setFiles(files); }
        } else setError(copy.runError);
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof ApiError && err.code==='attachment_context_changed'
        ?copy.contextError:attempted ? copy.sendError : copy.createError);
    } finally {
      if (!controller.signal.aborted) {
        if(interrupted && current) {
          window.clearInterval(timer);
          setLoading(true);
          setBusy(false);
          setError('');
          setAnswer('');
          setPending('');
          setRun('');
          stream.current=null;
          setReconnect(value=>value+1);
          return;
        }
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
            onUpdated();
            setSelection(history.attachment_context);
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

  useEffect(() => {
    if (!fresh.current) return;
    fresh.current = false;
    onConsumed();
    void submit();
  }, []);

  useLayoutEffect(()=>{
    setWide(false);
    if (!panel) return;
    const dialog=details.current!;
    const narrow=window.matchMedia('(max-width: 1100px)');
    const sync=()=>{
      dialog.close();
      if (narrow.matches) dialog.showModal();
      else dialog.show();
      dialog.scrollTop=0;
    };
    const escape=(event:KeyboardEvent)=>{
      if (event.key==='Escape' && !narrow.matches) setPanel(null);
    };
    sync();
    narrow.addEventListener('change',sync);
    document.addEventListener('keydown',escape);
    return ()=>{
      narrow.removeEventListener('change',sync);
      document.removeEventListener('keydown',escape);
      dialog.close();
    };
  },[panel]);

  useLayoutEffect(()=>{
    const pane=readingPane.current;
    if (!pane) return;
    const saved=anchor.current;
    if (follow.current) pane.scrollTop=pane.scrollHeight;
    else if (saved?.node.isConnected) pane.scrollTop+=saved.node.getBoundingClientRect().top-saved.offset;
  },[panel]);

  function executionButton(id:string) {
    const current=id===latestRun;
    const last=current ? steps.at(-1)?.type : undefined;
    const label=current && busy && !elapsed ? copy.runStates.running :
      last==='run.failed' || last==='run.cancelled' ? copy.stage[last] : copy.execution;
    return <button type="button" className="execution-trigger" data-state={last}
      aria-expanded={panel===id} aria-controls="chat-details"
      onClick={()=>setPanel(panel===id ? null : id)}>
      <HistoryOutlined/> {label}
      {current && elapsed && <small>{elapsed}</small>}
      {current && !elapsed && busy && <LiveDuration start={startedAt}/>}
    </button>;
  }

  return <section className={panel ? 'conversation inspecting' : 'conversation'}>
    <header>
      <button title={copy.back} aria-label={copy.back} onClick={onBack}><ArrowLeftOutlined/></button>
      <EntityAvatar className="avatar" url={agent?.avatar_url} fallback={Array.from(name)[0]} />
      <h1><button title={copy.info} onClick={()=>{setPanel(panel==='work' ? null : 'work');}}>{name} <InfoCircleOutlined/></button></h1>
      {agent && <small>{agent.work_enabled===false ? copy.disabled : agent.profile?.work_status==='working' ? copy.working : copy.available}</small>}
      <button className="work-open" onClick={()=>{setPanel(panel==='work' ? null : 'work');}}>{copy.panel}</button>
      <button type="button" className="new-chat" onClick={startNew} disabled={reading || loading || busy || (!conversation && messages.length === 0)}>
        {copy.newChat}
      </button>
    </header>
    <dialog ref={details} id="chat-details" onCancel={()=>setPanel(null)}
      className={wide && panel!=='work' ? 'employee-info chat-details trace-wide' : 'employee-info chat-details'} aria-label={panel==='work'?copy.panel:copy.execution}>
      <div className="detail-heading">
        <h2>{panel==='work'?copy.panel:copy.execution}</h2>
        {panel && panel!=='work' && <button type="button" className="trace-expand" aria-pressed={wide}
          onClick={()=>setWide(!wide)}>{wide ? traceCopy.compact : traceCopy.wide}</button>}
        <button aria-label={copy.close} onClick={()=>setPanel(null)}><CloseOutlined/></button>
      </div>
      {panel==='work' ? <>
        <h3>{name}</h3>
        <p>{[agent?.profile?.department_name,agent?.profile?.job_title,agent?.profile?.employee_no].filter(Boolean).join(' · ')}</p>
        <p>{agent?.profile?.job_description || agent?.description || copy.materials}</p>
        {!!agent?.tags?.length && <><h3>{copy.skills}</h3><p>{agent.tags.join(' · ')}</p></>}
        <p>{agent?.team_names?.join(' · ')}</p>
        {panel && busy && <Timeline steps={steps}/>}
        {panel && conversation && <WorkPanel key={conversation.id+String(busy)} cid={conversation.id}/>}
      </> : panel && conversation && <ExecutionTrace key={panel} runId={panel}>
        <h3>{name}</h3>
        {panel===latestRun && (busy || steps.length>0)
          ? <ExecutionSummary steps={steps} status={busy || elapsed ? stage : copy.executionUnknown} elapsed={elapsed} start={busy ? startedAt : undefined}/>
          : <RunHistory canViewPrompt={canViewPrompt} key={panel} cid={conversation.id} runId={panel}/>}
      </ExecutionTrace>}
    </dialog>
    <div ref={readingPane} className="messages" onScroll={e=>{
      const el=e.currentTarget;
      follow.current=el.scrollHeight-el.scrollTop-el.clientHeight<65;
      if (follow.current) {
        anchor.current=null;
        setAway(false);
        return;
      }
      const top=el.getBoundingClientRect().top;
      const node=Array.from(el.children).find(child=>child.getBoundingClientRect().bottom>top);
      anchor.current=node ? {node,offset:node.getBoundingClientRect().top} : null;
      setAway(true);
    }}>
      {!loading && !busy && !error && !pending && messages.length===0 && <section className="welcome-agent">
        <EntityAvatar className="avatar" url={agent?.avatar_url} fallback={<RobotOutlined/>} />
        <h2>{agent?.profile?.job_title || name}</h2>
        {(agent?.profile?.job_description || agent?.description) &&
          <p><strong>{copy.skills} · </strong>{agent?.profile?.job_description || agent?.description}</p>}
        <p>{copy.materials}</p>
        <div className="actions">{shortcuts.map(([label,prompt],i)=>
          <button key={i} onClick={()=>insert(prompt)}>{label}<ArrowUpOutlined/></button>)}</div>
      </section>}
      {hasMore && <button disabled={busy || loading} onClick={()=>{follow.current=false;void earlier();}}>{copy.earlier}</button>}
      {loading && <p role="status">{copy.loading}</p>}
      {messages.map(message => <div className={message.role==='user'?'message mine':'message'} key={message.id}>
        {message.role!=='user' && <EntityAvatar className="avatar" url={agent?.avatar_url} fallback={Array.from(name)[0]} />}
        <div><strong>{message.role === 'user' ? copy.you : name}</strong>
          {message.created_at && <time title={new Date(message.created_at).toLocaleString()}>{new Date(message.created_at).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}</time>}
          {message.role==='assistant' ? <><Answer text={message.content}>
            {message===messages.at(-1) && !busy && !loading && !reading && !draft && <>
              {!files.length && messages.at(-2)?.role==='user' &&
                <button onClick={()=>{
                  if (window.confirm(copy.retryConfirm)) void submit(messages.at(-2)?.content);
                }}>{copy.retryAnswer}</button>}
              <button className="feedback" onClick={()=>insert(copy.feedbackPrompt)}>{copy.feedback}</button>
            </>}
          {message.run_id && executionButton(message.run_id)}
          </Answer>
          {conversation && <DocumentCard cid={conversation.id} message={message}/>}</> :
            <><ChatContent content={message.content}/>
              {conversation && message.role==='user' && <SaveLink cid={conversation.id} message={message}/>}</>}
              {message.attachments?.map(file=><Attachment key={file.id} file={file}
                disabled={busy||reading||allFiles.length>=10||allFiles.some(f=>f.id===file.id)||total(allFiles)+file.size_bytes>100*1024**2}
                reuse={()=>setFiles(current=>[...current,file])}/>)}
        </div>
      </div>)}
      {pending && <div className="pending"><ChatContent content={pending}/></div>}
      {answer && <div className="message">
        <EntityAvatar className="avatar" url={agent?.avatar_url} fallback={<RobotOutlined />} />
        <div><strong>{name}</strong><p className="typing">{answer}</p></div>
      </div>}
      {latestRun && !messages.some(m=>m.role==='assistant' && m.run_id===latestRun) &&
        <div className="actions execution-progress">{executionButton(latestRun)}
          {busy && <small role="status">{stage}</small>}
        </div>}
      {run && panel!==run && <PendingControls key={run} run={run}/>}
      {busy && !latestRun && <small role="status">{stage}</small>}
      {!busy && conversation && <ReviewActions id={conversation.id}/>}
      {error && <p role="alert">{error}</p>}
      <div ref={bottom}/>
    </div>
    <div className="composer-wrap">
    {away && messages.length>0 && <button className="jump" title={copy.bottom} onClick={()=>bottom.current?.scrollIntoView({block:'nearest'})}><ArrowDownOutlined/></button>}
    <form className="composer" onSubmit={event => { event.preventDefault(); void submit(); }}>
      {activeFiles.length>0 && <div className="context-files">
        <header><strong>{copy.contextFiles} · {activeFiles.length}</strong>
          <button type="button" disabled={busy||reading} onClick={()=>void removeReference()}>{copy.clearContext}</button>
        </header>
        <div className="context-items">{activeFiles.map(file=><span key={file.id}>
          <b title={file.name}>{file.name}</b><small>{Math.ceil(file.size_bytes/1024)} KB</small>
          <button type="button" disabled={busy||reading} aria-label={copy.removeContext+' '+file.name}
            title={copy.removeContext} onClick={()=>void removeReference(file.id)}>×</button>
        </span>)}</div>
        <small>{copy.contextHint}</small>
      </div>}
      <textarea ref={input} rows={1} title={copy.keyboard} aria-label={copy.message} placeholder={copy.to.replace('{name}',name)}
        onKeyDown={event=>{
          if (event.key==='Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode!==229) {
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }
        }} onPaste={paste.onPaste} disabled={busy}
        value={draft} onChange={event => setDraft(event.target.value)} />
      {attachError && <p className="composer-alert" role="alert">{attachError}</p>}
      {paste.notice && <small className="composer-note" role="status">{paste.notice}</small>}
      {limit && <p className="composer-alert" role="alert">{limit}</p>}
      <div className="composer-bar">
        <div className="composer-menu-anchor" ref={attachRef}>
          <button type="button" className="composer-plus" aria-label={attachCopy.upload} title={attachCopy.upload}
            aria-haspopup="menu" aria-expanded={attachMenu} disabled={busy || reading}
            onClick={()=>setAttachMenu(open=>!open)}>
            <PlusOutlined aria-hidden="true"/>
          </button>
          {attachMenu && <div className="composer-popover attach-menu" role="menu" aria-label={attachCopy.upload}>
            <button type="button" role="menuitem" onClick={()=>{setAttachMenu(false);fileInput.current?.click();}}>
              <PaperClipOutlined aria-hidden="true"/><span>{attachCopy.upload}</span>
            </button>
            <button type="button" role="menuitem" disabled={files.length+activeFiles.length>=10}
              onClick={()=>{setAttachMenu(false);setPickerOpen(true);}}>
              <FolderOpenOutlined aria-hidden="true"/><span>{attachCopy.pickFile}</span>
            </button>
          </div>}
        </div>
        <input type="file" hidden ref={fileInput} multiple accept={fileAccept}
          onChange={event=>{void addFiles(Array.from(event.target.files || [])); event.target.value='';}}/>
        <FilePicker hideTrigger open={pickerOpen} onClose={()=>setPickerOpen(false)}
          files={[...activeFiles,...files]} disabled={busy || reading} onPick={file=>{paste.clear();setFiles([...files,file]);}}/>

        <ComposerFiles chat files={files} reading={reading} onRemove={()=>setAttachError('')}
          onChange={next=>{paste.clear();setFiles(next);}}/>

        <span className="composer-spacer"/>

        <div className="composer-tools">{used>=7200 && <small>{used} / 8000</small>}
          {run ? <button type="button" className="send" disabled={stopping} onClick={()=>void stop()}>{copy.stop}</button>
            : <button aria-label={copy.send} title={copy.send} className="primary send" disabled={busy || reading || loading || !!limit || !draft.trim()}><ArrowUpOutlined/></button>}
        </div>
      </div>
    </form>
    </div>
  </section>;
}
