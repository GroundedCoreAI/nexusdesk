import { useEffect, useState } from 'react';
import { ApiError, request, streamTraceEvents } from '../../shared/api/client';

export interface TraceResource {
  kind:string;
  name:string|null;
  status?:string;
  duration?:number|null;
  version?:number;
  size?:number;
  hits?:number;
  query?:string|null;
  action?:string;
}

export interface TraceRecord {
  id:string;
  name:string|null;
  input:string|null;
  output:string|null;
  truncated?:boolean;
}

export interface TraceTeam extends TraceRecord {
  mode:string;
}

export interface TraceStep {step:string;status:'pending'|'inProgress'|'completed'}
export interface TraceActivity {
  seq:number;
  at:string;
  kind:string;
  phase:string;
  command?:string;
  duration_ms?:number;
  exit_code?:number;
  summary?:string;
  tool?:string;
  changes?:Array<{path:string;kind:'add'|'update'|'delete';added?:number;removed?:number}>;
}

export interface TraceControl {
  id:string;
  turn:string;
  kind:'channel'|'steer'|'input'|'file'|'command';
  state:'pending'|'open'|'queued'|'sending'|'failed'|'delivered';
  display:{steer?:boolean; allow?:boolean; command?:string; question?:string; options?:string[]};
}

export interface TraceNode extends TraceRecord {
  controls?:TraceControl[];
  engine:string|null;
  role:string;
  team:string|null;
  version:string|null;
  status:string;
  delivery:string;
  demo:boolean;
  waiting:boolean;
  diagnostics:string[];
  error:string|null;
  event_seq?:number;
  activity?:TraceActivity[];
  plan?:TraceStep[];
  preview?:string;
  tokens?:number;
  resources:TraceResource[];
  attachment_count:number;
  created_at:string;
  started_at:string|null;
  elapsed_ms:number|null;
  idle_ms:number|null;
  timeout_seconds:number|null;
  remaining_ms:number|null;
}

interface Trace {
  trace_id:string;
  nodes:TraceNode[];
  teams:TraceTeam[];
  delivery?:string;
}

export const terminal=(node:TraceNode)=>['completed','failed','cancelled'].includes(node.status);

export function useExecutionTrace(runId:string){
  const [data,setData]=useState<Trace>();
  const [error,setError]=useState(false);
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    const signal=controller.signal;
    let timer:number|undefined;
    let failures=0;
    let done=false;
    let reconnects=0;
    let nextAttempt=0;
    setData(undefined);
    setError(false);

    function apply(snapshot:Trace){
      if(signal.aborted || done || snapshot?.trace_id!==runId
         || !snapshot.nodes?.some(n=>n.id===runId)) return false;
      // Snapshots replace the entire tree, including newly discovered workers.
      setData(previous=>{
        const previews=new Map(previous?.nodes.map(n=>[n.id,n.preview]));
        return {...snapshot,nodes:snapshot.nodes.map(n=>terminal(n) ? n :
          {...n,preview:previews.get(n.id)})};
      });
      setError(false);
      failures=0;
      done=snapshot.nodes.every(terminal);
      return true;
    }

    function revoke(){
      controller.abort();
      setData(undefined);
      setError(true);
    }

    async function connect(){
      if(signal.aborted || done) return;
      const stream=new AbortController();
      const cancel=()=>stream.abort();
      const reset=()=>{
        window.clearTimeout(timer);
        timer=window.setTimeout(cancel,6500);
      };
      signal.addEventListener('abort',cancel);
      reset();
      try{
        await streamTraceEvents(runId,stream.signal,event=>{
          if(stream.signal.aborted || done) return;
          if(event.type==='trace.revoked'){revoke();return;}
          if(event.type==='trace.snapshot'){
            if(!apply(event.data as unknown as Trace)){cancel();return;}
            reconnects=0;
            if(done) cancel();
            else reset();
          }else if(event.type==='trace.preview' && event.data.trace_id===runId){
            const text=event.data.text as Record<string,unknown>;
            setData(previous=>previous && {...previous,nodes:previous.nodes.map(n=>{
              const preview=text?.[n.id];
              return !terminal(n) && typeof preview==='string' ? {...n,preview} : n;
            })});
          }
        });
      }catch(err){
        if(err instanceof ApiError && [401,403].includes(err.status)) revoke();
      }finally{
        signal.removeEventListener('abort',cancel);
        window.clearTimeout(timer);
      }
      if(!signal.aborted && !done){
        reconnects++;
        nextAttempt=Date.now()+Math.min(30000,2000*2**(reconnects-1));
        await poll();
      }
    }

    async function poll(){
      if(signal.aborted || done) return;
      try{
        const snapshot=await request<Trace>('/runs/'+encodeURIComponent(runId)+'/trace',{
          signal,cache:'no-store',
        });
        if(!apply(snapshot)) throw new Error();
      }catch(err){
        if(signal.aborted) return;
        if(err instanceof ApiError && [401,403,404].includes(err.status)){revoke();return;}
        setError(true);
        if(++failures>=3) return;
      }
      if(!done && !signal.aborted){
        timer=window.setTimeout(()=>{void (Date.now()>=nextAttempt ? connect() : poll());},2000);
      }
    }
    void connect();
    return ()=>{controller.abort();window.clearTimeout(timer);};
  },[runId,attempt]);
  return {data:data?.trace_id===runId ? data : undefined,error,retry:()=>setAttempt(value=>value+1)};
}
