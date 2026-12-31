import { useEffect, useState } from 'react';
import { Tabs, Typography } from 'antd';
import { api } from '../api/client';
import { t } from '../../i18n';
import { Badge } from './ui';
import { ExecutionSteps, useExecutionSteps } from './ExecutionSteps';
import './run-overview.css';

interface EventRow { id:number; type:string; data:Record<string,unknown> }
interface Call {
  operation?:string; profile_id?:string; profile_version?:number; tool_name?:string;
  tool_version?:number; status:string; error_code?:string; duration_ms?:number;
}
interface Detail {
  sandbox_phase?:string;
  sandbox_timing_ms?:Record<string,number>;
  service_actor?: string;
  id:string; status:string; engine?:string; protocol?:string; agent_version?:number;
  created_at:string; started_at?:string; finished_at?:string; error_code?:string;
  termination_reason?:'user'|'parent'|'timeout'|'resource'|'recovered'|'cancelled'|'abnormal';
  has_prompt:boolean|null; skills:{id:string;version:number}[]|null;
  usage:Record<string,number>; models:Call[]; tools:Call[];
  timeline:{seq:number;type:string;created_at:string;trace_id?:string;source?:string}[];
}
const labels:Record<string,string> = {
  'run.queued':'created','run.started':'start','run.completed':'end','run.failed':'fail',
  'run.cancelled':'cancel','codex.thread.started':'thread','codex.turn.started':'turn',
  'codex.item.completed':'item','codex.message.completed':'answer','codex.turn.completed':'finish',
  'model.started':'model','model.completed':'model','tool.started':'tool','tool.completed':'tool',
};
const label = (key:string) => t('runDetail.'+key);
function elapsed(start?:string,end?:string) {
  if (!start || !end) return '—';
  const ms=Date.parse(end)-Date.parse(start);
  return ms>=0 ? (ms<1000 ? ms+' ms' : (ms/1000).toFixed(2)+' s') : '—';
}

export function RunOverview({id,events,finished}:{id:string;events:EventRow[];finished:boolean}) {
  const [detail,setDetail]=useState<Detail>();
  const [failed,setFailed]=useState<'ownerUnavailable' | 'error'>();
  const [revision,retry]=useState(0);
  const terminal = finished || (detail?.id === id && ['completed','failed','cancelled'].includes(detail.status));
  const page=useExecutionSteps('/observability/runs/'+id+'/steps',terminal,revision);
  useEffect(()=>{
    const controller=new AbortController();
    let timer:number|undefined;
    async function load() {
      try {
        const row=await api<Detail>('/observability/runs/'+id+'/detail',{signal:controller.signal});
        if (controller.signal.aborted || row.id!==id) return;
        setDetail(row);
        setFailed(undefined);
        if (!finished && ['queued','running'].includes(row.status)) timer=window.setTimeout(load,3500);
      } catch (error) {
        if (!controller.signal.aborted) {
          setFailed(error instanceof Error && error.message === '403 · OWNER_UNRESOLVED'
            ? 'ownerUnavailable' : 'error');
        }
      }
    }
    void load();
    return ()=>{controller.abort();window.clearTimeout(timer);};
  },[id,finished,revision]);
  if (failed === 'ownerUnavailable') return <p role="alert">{label(failed)}</p>;
  if (failed) return <p role="alert">{label('error')} <button onClick={()=>retry(n=>n+1)}>{label('retry')}</button></p>;
  if (!detail) return null;
  const d=detail;
  const history=d.engine==='codex' ? undefined : page;
  const linked=new Set(history?.items.map(step=>step.event_seq));
  const remaining=d.timeline.filter(event=>!linked.has(event.seq));
  const trace=d.timeline.find(e=>e.trace_id)?.trace_id;
  const first=d.sandbox_timing_ms?.run_first_text_ms ?? page?.items.find(s=>s.kind==='model.completed')?.facts.first_token_ms ?? events.find(e=>e.type==='model.completed')?.data.first_token_ms;
  const usage={...d.usage};
  const native=events.some(e=>e.type==='codex.turn.completed');
  const records=events.filter(e=>e.type===(native?'codex.turn.completed':'model.completed'))
    .map(e=>e.data.usage as Record<string,unknown>|undefined);
  if (!Object.keys(usage).length && records.length && events[0]?.type==='run.queued') {
    for (const field of ['input_tokens','output_tokens','total_tokens','cached_input_tokens','reasoning_output_tokens']) {
      const values=records.map(r=>r?.[field]);
      if (values.every((n):n is number=>typeof n==='number' && Number.isSafeInteger(n) && n>=0))
        usage[field]=values.reduce((sum,n)=>sum+n,0);
    }
    if (usage.input_tokens!=null && usage.output_tokens!=null)
      usage.total_tokens ??= usage.input_tokens+usage.output_tokens;
  }
  const metrics=[
    ['total',elapsed(d.created_at,d.finished_at)],['queue',elapsed(d.created_at,d.started_at)],
    ['execution',elapsed(d.started_at,d.finished_at)],['first',typeof first==='number'?first+' ms':'—'],
    ['usage',usage.total_tokens?.toLocaleString() ?? '—'],
  ];
  for(const key of ['queue_ms','allocation_ms','input_ms','engine_ms','first_delta_ms','first_text_ms']){
    const value=d.sandbox_timing_ms?.[key];
    if(typeof value==='number') metrics.push([key,value+' ms']);
  }
  const calls=[...d.models,...d.tools];
  return <section className="run-overview">
    <div className="run-identity"><Badge value={d.status}/>
      {d.sandbox_phase && <span role="status">{t('sandboxPhase.'+d.sandbox_phase)}</span>}
      <strong>{d.engine==='codex' && d.protocol==='cli_exec'?'Codex CLI':d.engine || '—'}</strong>
      <Typography.Text copyable>{id}</Typography.Text>
      {trace && <Typography.Text copyable={{text:trace}}>Trace ID · {trace}</Typography.Text>}
    </div>
    {d.error_code && <p role="alert" className="error-text">{d.error_code}</p>}
    {d.service_actor && <p>{label('serviceActor')} · <code>{d.service_actor}</code></p>}
    {d.termination_reason && <p>{label('termination.'+d.termination_reason)}</p>}
    <div className="run-metrics">{metrics.map(([key,value])=><div key={key}><small>{label(key)}</small><b>{value}</b></div>)}</div>
    <div className="run-identity">{Object.entries({input:'input_tokens',output:'output_tokens',cache:'cached_input_tokens',reasoning:'reasoning_output_tokens'}).map(([key,field])=>
      usage[field]!=null && <span key={key}>{label(key)} · {usage[field].toLocaleString()}</span>)}</div>
    <Tabs size="small" items={[
      {key:'timeline',label:label('timeline'),children:<div className="run-steps">
        {history && history.coverage!=='complete' && <small>{label(history.coverage)}</small>}
        {history && history.items.length>0 && <ExecutionSteps page={history} refresh={()=>retry(n=>n+1)}/>}
        {d.timeline.length===200 && remaining.length>0 && <small>{label('latest')}</small>}
        {!d.timeline.length && !history?.items.length && label('missing')}
        {remaining.map(e=><div key={e.seq}>
          <time title={e.created_at}>{new Date(e.created_at).toLocaleTimeString([], {hour12:false,fractionalSecondDigits:3,hour:'2-digit',minute:'2-digit',second:'2-digit'})}</time>
          <strong>{labels[e.type]?label(labels[e.type]):e.source}</strong><code>{e.type}</code>
        </div>)}
      </div>},
      {key:'calls',label:label('calls'),children:<div className="run-steps">
        {!calls.length && label('missing')}
        {calls.map((call,i)=><div key={i}>
          <strong>{call.tool_name ?? call.operation} {call.profile_id} {call.profile_version ?? call.tool_version}</strong>
          <Badge value={call.status}/><span>{call.duration_ms==null?'—':call.duration_ms+' ms'}</span>
          {call.error_code && <code>{call.error_code}</code>}</div>)}
      </div>},
      {key:'config',label:label('context'),children:<div className="run-steps">
        <div>{t('AI 员工')} · {d.agent_version ? 'v'+d.agent_version:'—'}</div>
        <div>{label('prompt')} · {d.has_prompt==null?label('missing'):d.has_prompt?label('available'):t('无')}</div>
        <div>{label('skills')} · {d.skills?.length ?? label('missing')}</div>
        {d.skills?.map(s=><div key={s.id}><code>{s.id}</code> v{s.version}</div>)}
      </div>},
    ]}/>
  </section>;
}
