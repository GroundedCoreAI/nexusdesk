import { useEffect, useState } from 'react';
import { ApiError, request, streamRunEvents } from '../../shared/api/client';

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
  event_seq?:number;
  activity?:Array<{seq:number;at:string;kind:string;phase:string}>;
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
    const streams=new Map<string,AbortController>();
    let busy=false;
    let dirty=false;
    function refresh(){
      if(controller.signal.aborted || dirty) return;
      dirty=true;
      if(!busy){
        window.clearTimeout(timer);
        timer=window.setTimeout(update,250);
      }
    }
    function subscribe(nodes:TraceNode[]){
      // Keep connections available for the main chat and snapshot requests.
      const active=nodes.filter(n=>!terminal(n) && n.id!==runId).slice(0,3);
      for(const [id,listener] of streams){
        if(!active.some(n=>n.id===id)){
          listener.abort();
          streams.delete(id);
        }
      }
      for(const node of active){
        if(streams.has(node.id) || node.event_seq==null) continue;
        const listener=new AbortController();
        streams.set(node.id,listener);
        void streamRunEvents(node.id,node.event_seq,listener.signal,refresh)
          .catch(()=>{/* Snapshot polling covers disconnects and replay gaps. */})
          .finally(()=>{
            if(streams.get(node.id)===listener) streams.delete(node.id);
          });
      }
    }
    function stop(){
      controller.abort();
      streams.forEach(listener=>listener.abort());
      window.clearTimeout(timer);
    }
    async function update(){
      dirty=false;
      busy=true;
      try {
        const snapshot=await request<Trace>('/runs/'+encodeURIComponent(runId)+'/trace',{
          signal:controller.signal,cache:'no-store',
        });
        if(controller.signal.aborted) return;
        if(!snapshot?.nodes?.length || !snapshot.nodes.some(n=>n.id===runId)) throw new Error();
        subscribe(snapshot.nodes);
        setData(snapshot);
        setError(false);
        failures=0;
        if(snapshot.nodes.every(terminal)) return;
      } catch (err) {
        if(controller.signal.aborted) return;
        setError(true);
        if(err instanceof ApiError && [401,403,404].includes(err.status)){
          stop();
          setData(undefined);
          return;
        }
        if(++failures>=3){stop();return;}
      }
      busy=false;
      timer=window.setTimeout(update,dirty && !failures ? 250 : 2000);
    }
    void update();
    return stop;
  },[runId,attempt]);
  return {data,error,retry:()=>setAttempt(value=>value+1)};
}
