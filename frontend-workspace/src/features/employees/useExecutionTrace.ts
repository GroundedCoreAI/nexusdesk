import { useEffect, useState } from 'react';
import { ApiError, request } from '../../shared/api/client';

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

export interface TraceNode extends TraceRecord {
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
    let timer:number|undefined;
    let failures=0;
    async function update(){
      try {
        const snapshot=await request<Trace>('/runs/'+encodeURIComponent(runId)+'/trace',{
          signal:controller.signal,cache:'no-store',
        });
        if(controller.signal.aborted) return;
        if(!snapshot?.nodes?.length || !snapshot.nodes.some(n=>n.id===runId)) throw new Error();
        setData(snapshot);
        setError(false);
        failures=0;
        if(snapshot.nodes.every(terminal)) return;
      } catch (err) {
        if(controller.signal.aborted) return;
        setError(true);
        if(err instanceof ApiError && [401,403,404].includes(err.status)){
          setData(undefined);
          return;
        }
        if(++failures>=3) return;
      }
      timer=window.setTimeout(update,2000);
    }
    void update();
    return ()=>{controller.abort();window.clearTimeout(timer);};
  },[runId,attempt]);
  return {data,error,retry:()=>setAttempt(value=>value+1)};
}
