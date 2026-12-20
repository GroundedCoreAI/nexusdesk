import { useEffect, useState } from 'react';
import { useResource } from '../dispatch/api';
import { Timeline, stepLabel, type Step } from './WorkPanel';
import c from './zh-CN.json';

export function LiveDuration({start}:{start:number}) {
  const [now,setNow]=useState(()=>performance.now());
  useEffect(()=>{
    const timer=window.setInterval(()=>setNow(performance.now()),500);
    return ()=>window.clearInterval(timer);
  },[]);
  return <small>{((now-start)/1000).toFixed(1)} s</small>;
}

export function ExecutionSummary({steps, status, elapsed, start}: {
  steps:Step[]; status:string; elapsed?:string; start?:number;
}) {
  const tools=steps.filter(step=>step.type==='tool.completed');
  const last=steps.at(-1)?.type;
  return <>
    <div className="execution-summary" role="status" data-state={last}>
      <strong>{status}</strong>
      {(elapsed || start!==undefined) && <span>{c.duration} · {elapsed || <LiveDuration start={start!}/>}</span>}
      {tools.length>0 && <span>{c.executionTools} · {tools.length}</span>}
    </div>
    <h3>{c.executionProcess}</h3>
    <Timeline steps={steps}/>
  </>;
}

export function RunHistory({cid,runId}:{cid:string;runId:string}) {
  const {data,notice,refresh}=useResource<{items:Step[]}>(
    '/conversations/'+cid+'/workspace-steps?run_id='+encodeURIComponent(runId));
  const steps=data?.items.filter(item=>item.run_id===runId).reverse() ?? [];
  const last=steps.at(-1);
  const start=steps.find(step=>step.type==='run.queued' || step.type==='run.started');
  const ended=last && ['run.completed','run.failed','run.cancelled'].includes(last.type);
  const duration=ended && start?.created_at && last.created_at
    ? Date.parse(last.created_at)-Date.parse(start.created_at) : NaN;
  return <>
    {notice}
    {data && !last && <p>{c.emptySteps}</p>}
    {last && <ExecutionSummary steps={steps} status={stepLabel(last)}
      elapsed={duration>=0 ? (duration/1000).toFixed(1)+' s' : undefined}/>}
    <button onClick={refresh}>{c.refresh}</button>
  </>;
}
