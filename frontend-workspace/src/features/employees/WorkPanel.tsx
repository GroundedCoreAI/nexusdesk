import { useState } from 'react';
import { CheckOutlined, FileTextOutlined, PlusOutlined } from '@ant-design/icons';
import { request, storeConversation, type HistoryItem } from '../../shared/api/client';
import { useResource } from '../dispatch/api';
import { Export } from '../dispatch/Export';
import c from './zh-CN.json';

export interface Step {
  type:string;
  name?:string;
  duration_ms?:number;
  result_chars?:number;
  progress?:unknown;
  context_budget?:unknown;
  total_tokens?:unknown;
  ok?:boolean;
  created_at?:string;
  run_id?:string;
}

function counter(record:unknown,key:string) {
  if (!record || typeof record!=='object') return;
  const value=(record as Record<string,unknown>)[key];
  return typeof value==='number' && Number.isSafeInteger(value) && value>=0 ? value : undefined;
}

function StepMetrics({step}:{step:Step}) {
  const covered=counter(step.progress,'covered');
  const total=counter(step.progress,'total');
  const file=counter(step.progress,'file_index');
  const input=counter(step.context_budget,'input_chars');
  const limit=counter(step.context_budget,'limit_chars');
  const removed=counter(step.context_budget,'removed_messages') ?? 0;
  const shortened=counter(step.context_budget,'compressed_messages') ?? 0;
  if (step.type==='tool.completed' && file && covered!==undefined && total) {
    return <small> · {c.attachmentIndex} {file} · {c.coverage} {covered}/{total} {c.chunks}</small>;
  }
  if (step.type==='model.completed' && input!==undefined && limit) {
    return <small> · {c.contextInput} {input}/{limit} {c.chars}
      {(removed>0 || shortened>0) && <> · {c.compacted}</>}
      {typeof step.total_tokens==='number' && <> · {step.total_tokens} {c.tokens}</>}
    </small>;
  }
  return null;
}

export function stepLabel(step:Step) {
  if (step.type==='model.completed' && !step.context_budget) return '';
  if (step.type==='tool.completed' && step.ok===false) return c.stage['tool.failed'];
  return Object.hasOwn(c.stage,step.type) ? c.stage[step.type as keyof typeof c.stage] : '';
}

export interface TimelineProps {steps:Step[]}
export function Timeline({steps}:TimelineProps) {
  const groups=new Map<string|undefined,Step[]>();
  for (const step of steps) {
    if (!groups.has(step.run_id)) groups.set(step.run_id,[]);
    groups.get(step.run_id)?.push(step);
  }
  return <div className="work-log">
    {!steps.length && <p>{c.emptySteps}</p>}
    {Array.from(groups).reverse().map(([id,events])=><section key={id || 'live'}>
      {id && events[0].created_at && <strong>{new Date(events[0].created_at!).toLocaleString()}</strong>}
      <ol>{events.map((step,index)=><li key={index}
        className={step.ok===false || step.type==='run.failed'?'step-error':''}>
        {stepLabel(step)} {step.type.startsWith('tool.') && <b>{step.name}</b>}
        {typeof step.duration_ms==='number' && <small> · {step.duration_ms} ms</small>}
        {typeof step.result_chars==='number' && <small> · {step.result_chars} {c.chars}</small>}
        <StepMetrics step={step}/>
        {step.ok===false && <small> · {c.failedTool}</small>}
      </li>)}</ol>
    </section>)}
  </div>;
}

export interface SaveProps {cid:string; message:HistoryItem}
export function SaveLink({cid,message}:SaveProps) {
  const [state,setState]=useState<'idle'|'busy'|'saved'|'error'>('idle');
  async function save() {
    setState('busy');
    try {
      await request('/conversations/'+cid+'/workspace-links/'+message.role+'/'+message.id,{method:'PUT'});
      setState('saved');
    } catch {setState('error');}
  }
  return <button className="save-link" title={c.linkHint} disabled={state==='busy'||state==='saved'} onClick={()=>void save()}>
    {state==='saved'?<CheckOutlined/>:<PlusOutlined/>}
    {state==='saved'?c.saved:state==='error'?c.saveError:message.role==='user'?c.saveWork:c.saveResult}
  </button>;
}

interface LinkItem {
  id:string; agent_id:string; agent_name:string; conversation_id:string;
  content:string; status:string|null; saved_at:string;
}

export interface LinksProps {results:boolean; cid?:string}
export function Links({results,cid}:LinksProps) {
  const [page,setPage]=useState(1);
  const {data,notice,refresh}=useResource<{items:LinkItem[];has_more:boolean}>(
    '/workspace-links?role='+(results?'assistant':'user')+'&page='+page+(cid?'&cid='+cid:''));
  return <section className="work-links">
    <div className="actions"><h3>{results?c.results:c.work}</h3>
      <button onClick={refresh}>{c.refresh}</button></div>
    {notice}
    {data?.items?.length===0 && <p>{c.emptyLinks}</p>}
    {data?.items?.map(item=><article key={item.id}>
      <strong>{item.agent_name}</strong> <small>{new Date(item.saved_at).toLocaleString()}</small>
      {item.status && <span> · {c.runStates[item.status as keyof typeof c.runStates] || c.unknownState}</span>}
      <details><summary>{item.content.slice(0,72)}</summary><pre>{item.content}</pre></details>
      <div className="actions">
        {results && <Export text={item.content}/>}
        {!cid && <button onClick={()=>{
          storeConversation({id:item.conversation_id,agentId:item.agent_id,agentName:item.agent_name});
          window.location.hash='#/employee-chat/'+item.agent_id;
        }}>{c.origin}</button>}
      </div>
    </article>)}
    <div className="actions">
      {page>1 && <button onClick={()=>setPage(page-1)}>{c.previous}</button>}
      {data?.has_more && <button onClick={()=>setPage(page+1)}>{c.next}</button>}
    </div>
  </section>;
}

export interface PanelProps {cid:string}
export function WorkPanel({cid}:PanelProps) {
  const {data,notice,refresh}=useResource<{items:Step[]}>('/conversations/'+cid+'/workspace-steps');
  return <>
    <div className="actions"><h3>{c.steps}</h3><button onClick={refresh}>{c.refresh}</button></div>
    {notice}
    {data && <><small>{c.historySteps}</small><Timeline steps={[...data.items].reverse()}/></>}
    <Links cid={cid} results={false}/>
    <Links cid={cid} results/>
  </>;
}

export function DocumentCard({cid,message}:SaveProps) {
  const [preview,setPreview]=useState(false);
  return <section className="reply-card">
    <details onToggle={event=>setPreview(event.currentTarget.open)}><summary><FileTextOutlined/> {c.reply} · {Array.from(message.content).length} {c.chars} · {c.preview}</summary>
      {preview && <pre>{message.content}</pre>}
    </details>
    <div className="actions"><Export text={message.content}/><SaveLink cid={cid} message={message}/></div>
  </section>;
}
