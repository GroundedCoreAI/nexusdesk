import { useEffect, useRef, useState } from 'react';
import { ApiError, request } from '../../shared/api/client';
import type { TraceControl } from './useExecutionTrace';
import copy from './trace.zh-CN.json';

const c = copy.controls;

interface ControlProps { run:string; item:TraceControl }
export function ExecutionControls({run,item}:ControlProps) {
  const [value,setValue] = useState('');
  const [status,setStatus] = useState('');
  const busy = useRef(false);
  const retry = useRef<{payload:string; id:string} | null>(null);
  const {kind,display,state,turn,id} = item;
  const channel = kind === 'channel';
  const text = channel ? display.steer : kind === 'input';
  const disabled = status === c.sending || status === c.closed || status === c.queued;
  async function submit(decision:string) {
    if (busy.current || disabled) return;
    busy.current = true;
    setStatus(c.sending);
    const body = {decision,turn,value:['answer','steer'].includes(decision) ? value.trim() : undefined};
    const payload = JSON.stringify(body);
    try {
      const path = channel ? decision : 'interactions/'+id+'/respond';
      if (retry.current?.payload !== payload) retry.current = {payload,id:crypto.randomUUID()};
      await request('/runs/'+run+'/'+path, {method:'POST',body:decision==='cancel' ? undefined :
        JSON.stringify({...body,client_id:retry.current.id})});
      retry.current = null;
      setValue('');
      setStatus(decision==='steer' ? c.sent : c.queued);
    } catch(error) {
      setStatus(error instanceof ApiError && [403,404,409].includes(error.status) ? c.closed : c.failed);
    } finally { busy.current = false; }
  }
  if (!['pending','open'].includes(state)) {
    return <small role="status">{c[kind]} · {c[state]}</small>;
  }
  return <section className="trace-controls">
    <strong>{c[kind]}</strong>
    {display.command && <code>{display.command}</code>}
    {display.question && <p>{display.question}</p>}
    {text && <>
      {display.options?.map((option,index)=><button type="button" key={index} disabled={disabled}
        onClick={()=>setValue(option)}>{option}</button>)}
      <textarea aria-label={c[kind]} maxLength={4000} value={value} disabled={disabled}
        onChange={e=>setValue(e.target.value)} placeholder={c.hint}/>
      <button type="button" disabled={disabled || !value.trim()}
        onClick={()=>submit(channel?'steer':'answer')}>{channel?c.steer:c.answer}</button>
    </>}
    {display.allow && <button type="button" disabled={disabled} onClick={()=>submit('approve_once')}>{c.approve}</button>}
    <button type="button" disabled={disabled} onClick={()=>submit(channel?'cancel':'deny')}>{channel?c.cancel:c.deny}</button>
    <small role="status">{status}</small>
  </section>;
}


// Keep decisions reachable even when the execution inspector is closed.
export function PendingControls({run}:{run:string}) {
  const [phase,setPhase]=useState("");
  const [items,setItems]=useState<TraceControl[]>([]);
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    let timer:number|undefined;
    async function refresh() {
      try {
        const rows=await request<TraceControl[]>('/runs/'+encodeURIComponent(run)+'/interactions',{
          signal,cache:'no-store',headers:{'X-Sandbox-Phase':'1'},
        },headers=>{
          if(!signal.aborted) setPhase(headers.get('X-Sandbox-Phase') ?? '');
        });
        if(signal.aborted) return;
        setItems(rows.filter(item=>item.state==='pending'));
      } catch(err) {
        if(signal.aborted) return;
        setItems([]);
        setPhase("");
        if(err instanceof ApiError && [401,403,404].includes(err.status)) return;
      }
      timer=window.setTimeout(refresh,2000);
    }
    void refresh();
    return ()=>{controller.abort();window.clearTimeout(timer);};
  },[run]);
  const label=Object.entries(copy.sandboxPhase).find(([key])=>key===phase)?.[1];
  return <>{label && <small role="status">{label}</small>}{items.map(item=><ExecutionControls key={item.id} run={run} item={item}/>)}</>;
}
