import { useState, type ReactNode } from 'react';
import { ApartmentOutlined, RobotOutlined, TeamOutlined, NodeIndexOutlined } from '@ant-design/icons';
import {
  terminal, useExecutionTrace, type TraceNode, type TraceRecord, type TraceResource, type TraceTeam,
} from './useExecutionTrace';
import { ExecutionControls } from './ExecutionControls';
import common from './zh-CN.json';
import c from './trace.zh-CN.json';
import './trace.css';

function label(map:Record<string,string>,key:string,fallback=key) {
  return Object.hasOwn(map,key) ? map[key] : fallback;
}
function duration(ms:number) {
  return ms<1000 ? Math.round(ms)+' ms' : (ms/1000).toFixed(1)+' s';
}

export interface ResourceProps { resource:TraceResource }
function Resource({resource:r}:ResourceProps) {
  return <li>
    <div className="trace-resource-head">
      <span>{label(c.kind,r.kind)}</span>
      <strong>{r.name || c.unknown}{r.version!=null && ' · v'+r.version}</strong>
    </div>
    {r.query && <p>{c.query} · {r.query}</p>}
    {r.action && <p>{r.action}</p>}
    <small data-state={r.status}>{[
      r.status && label(c.state,r.status),
      r.duration!=null && duration(r.duration),
      r.hits!=null && c.hits+' '+r.hits,
      r.size!=null && r.size+' '+common.chars,
    ].filter(Boolean).join(' · ')}</small>
  </li>;
}

export interface ParameterProps { title:string; value:string|null }
function Parameter({title,value}:ParameterProps) {
  const [message,setMessage]=useState('');
  return <div>
    <div className="trace-param">
      <strong>{title}</strong>
      {value && <button type="button" onClick={async()=>{
        try { await navigator.clipboard.writeText(value); setMessage(c.copied); }
        catch { setMessage(common.copyError); }
      }}>{message || c.copy}</button>}
    </div>
    <pre>{value || c.empty}</pre>
  </div>;
}

export interface ExecutionTimelineProps { node:TraceNode }
function ExecutionTimeline({node}:ExecutionTimelineProps){
  const plan=node.plan ?? [];
  const completed=plan.filter(step=>step.status==='completed').length;
  return <>
    {plan.length>0 && <section className="trace-plan">
      <h3>{c.plan} <small>{completed} / {plan.length}</small></h3>
      <progress value={completed} max={plan.length} aria-label={c.plan}/>
      <ol>{plan.map((step,index)=><li key={index} data-step={step.status}>
        <span aria-hidden>{step.status==='completed'?'✓':step.status==='inProgress'?'●':'○'}</span>
        <span>{step.step}</span><small>{c.stepState[step.status]}</small>
      </li>)}</ol>
    </section>}
    {node.preview && !terminal(node) && <div className="trace-io trace-preview">
      <h3>{c.preview}</h3><pre>{node.preview}</pre>
    </div>}
    {!!node.activity?.length && <>
      <h3>{c.activity}</h3>
      <ol className="trace-activity">
        {node.activity.slice().reverse().map(e=><li key={e.seq} data-phase={e.phase}>
          <div className="trace-activity-heading">
            <time dateTime={e.at}>{new Date(e.at).toLocaleTimeString()}</time>
            <strong>{label(c.kindLabel,e.kind,c.unknown)}</strong>
            <small>{label(c.phaseLabel,e.phase,c.unknown)}</small>
          </div>
          {e.kind==='command_execution' && <div className="trace-command">
            {e.command && <code>{e.command}</code>}
            {e.exit_code!=null && <span>{c.exitCode} {e.exit_code}</span>}
            {e.duration_ms!=null && <span>{duration(e.duration_ms)}</span>}
          </div>}
          {e.tool && <code>{e.tool}</code>}
          {e.summary && <p>{e.summary}</p>}
          {e.changes?.map((file,index)=><div className="trace-change" key={index}>
            <small>{c.change[file.kind]}</small><code>{file.path}</code>
            {file.added!=null && <span>+{file.added}</span>}
            {file.removed!=null && <span>−{file.removed}</span>}
          </div>)}
        </li>)}
      </ol>
    </>}
  </>;
}

export interface DetailProps { entry:TraceNode|TraceTeam }
function Detail({entry}:DetailProps) {
  const node='resources' in entry ? entry : undefined;
  return <section className="trace-detail" aria-label={c.details}>
    <h3>{entry.name || c.unknown}</h3>
    {node && <>
      {!terminal(node) && node.controls?.map(item=><ExecutionControls key={item.id} run={node.id} item={item}/>)}
      <ExecutionTimeline node={node}/>
      <dl>
        <dt>{c.status}</dt><dd>{label(c.state,node.status)}</dd>
        <dt>{c.deliveryTitle}</dt><dd>{label(c.delivery,node.delivery,c.unknown)}</dd>
        {node.tokens!=null && <><dt>{c.tokens}</dt><dd>{node.tokens.toLocaleString()}</dd></>}
        <dt>{c.engine}</dt><dd>{node.engine || c.unknown}</dd>
        {node.started_at && <><dt>{c.start}</dt><dd>{new Date(node.started_at).toLocaleString()}</dd></>}
        {node.elapsed_ms!=null && <><dt>{c.timing}</dt><dd>{duration(node.elapsed_ms)}</dd></>}
        {node.timeout_seconds!=null && <><dt>{c.timeout}</dt><dd>{duration(node.timeout_seconds*1000)}</dd></>}
        {!terminal(node) && node.remaining_ms!=null && <><dt>{c.remaining}</dt><dd>{duration(node.remaining_ms)}</dd></>}
        {!terminal(node) && node.idle_ms!=null && <><dt>{c.idle}</dt><dd>{duration(node.idle_ms)}</dd></>}
        <dt>{c.attachments}</dt><dd>{node.attachment_count}</dd>
        {node.error && <><dt>{c.errorCode}</dt><dd data-state="failed">{node.error}</dd></>}
      </dl>
      {node.diagnostics?.map(code=><p key={code} className="trace-note">{label(c.diagnostic,code)}</p>)}
    </>}
    <small>{c.redacted}</small>
    <div className="trace-io">
      <Parameter title={node ? c.input : c.teamInput} value={entry.input}/>
      <Parameter title={node ? c.output : c.teamOutput} value={entry.output}/>
    </div>
    {entry.truncated && <small>{c.truncated}</small>}
    {node && node.resources.length>0 && <>
      <h3>{c.resourceFor} · {node.resources.length}</h3>
      <ul>{node.resources.map((r,i)=><Resource key={i} resource={r}/>)}</ul>
    </>}
    <small>{c.runId} · {entry.id}</small>
  </section>;
}

export interface ExecutionTraceProps { runId:string; children:ReactNode }
export function ExecutionTrace({runId,children}:ExecutionTraceProps) {
  const {data,error,retry}=useExecutionTrace(runId);
  const [tab,setTab]=useState<'title'|'resources'|'events'>('title');
  const [selected,setSelected]=useState('');
  const [filter,setFilter]=useState('');
  const root=data?.nodes.find(n=>n.id===runId);
  const warning=error && <p className="trace-note" role="status">
    {data ? c.stale : c.unavailable} <button type="button" onClick={retry}>{c.retry}</button>
  </p>;
  if(!data || !root) return <>{warning}{children}</>;
  const teams=data.teams || [];
  const others=data.nodes.filter(n=>n.id!==runId);
  const current=data.nodes.find(n=>n.id===selected) || teams.find(t=>t.id===selected) || root;
  const kinds=[...new Set(data.nodes.flatMap(n=>n.resources.map(r=>r.kind)))];
  const delivery=data.delivery || root.delivery;
  const entries=data.nodes.map(node=>({node,records:node.resources.filter(r=>!filter || filter===r.kind)}))
    .filter(group=>group.records.length>0);
  function row(node:TraceNode) {
    return <button key={node.id} type="button" aria-pressed={current.id===node.id}
      className="trace-node" onClick={()=>setSelected(node.id)}>
      <RobotOutlined/>
      <span><strong>{node.name || c.employee}{node.version && ' · v'+node.version}</strong>
        <small>{[label(c.role,node.role,c.employee),node.engine,
          node.elapsed_ms!=null && duration(node.elapsed_ms)].filter(Boolean).join(' · ')}</small>
        {node.activity?.slice(-1).map(e=><small key={e.seq}>
          {label(c.kindLabel,e.kind,c.unknown)} · {label(c.phaseLabel,e.phase,c.unknown)}
        </small>)}</span>
      <span data-state={node.demo?'demo':node.status}>
        {node.controls?.some(item=>item.state==='pending') ? c.controls.pending : node.demo ? c.delivery.demo : node.waiting ? c.state.waiting : label(c.state,node.status)}
      </span>
    </button>;
  }
  function team(entry:TraceTeam) {
    return <div className="trace-team" key={entry.id}>
      <button type="button" className="trace-node" aria-pressed={current.id===entry.id}
        onClick={()=>setSelected(entry.id)}>
        <TeamOutlined/><strong>{entry.name || c.team}</strong><small>{label(c.mode,entry.mode,c.team)}</small>
      </button>
      <div className="trace-branch">{others.filter(n=>n.team===entry.id).map(row)}</div>
    </div>;
  }
  return <div className="trace-view">
    {warning}
    <div className="trace-outcome" data-outcome={delivery}>
      <span>{c.deliveryTitle} · {label(c.delivery,delivery,c.unknown)}</span>
      <small>{[c.status+' · '+label(c.state,root.status),root.elapsed_ms!=null && duration(root.elapsed_ms),
        !error && !data.nodes.every(terminal) && c.live].filter(Boolean).join(' · ')}</small>
      {root.diagnostics?.map(code=><p key={code}>{label(c.diagnostic,code)}</p>)}
    </div>
    <div className="trace-tabs" role="group" aria-label={common.execution}>
      {(['title','resources','events'] as const).map(key=>
        <button type="button" key={key} aria-pressed={key===tab} onClick={()=>setTab(key)}>{c[key]}</button>)}
    </div>
    {tab==='title' && <div className="trace-columns">
      <div className="trace-tree">
        {row(root)}
        <div className="trace-branch">
          {teams.map(team)}
          {others.filter(n=>!teams.some(t=>t.id===n.team)).map(row)}
        </div>
      </div>
      <Detail key={current.id} entry={current}/>
    </div>}
    {tab==='resources' && <>
      <label className="trace-filter">{c.filter}
        <select value={filter} onChange={e=>setFilter(e.target.value)}>
          <option value="">{c.all}</option>
          {kinds.map(k=><option key={k} value={k}>{label(c.kind,k)}</option>)}
        </select>
      </label>
      <small>{c.rationale}</small>
      {!entries.length && <p>{c.resourceEmpty}</p>}
      {entries.map(({node,records})=><section key={node.id}>
        <button type="button" className="trace-link" onClick={()=>{setSelected(node.id);setTab('title');}}>
          <NodeIndexOutlined/> {node.name || c.employee} · {c.viewNode}</button>
        <ul>{records.map((r,i)=><Resource key={i} resource={r}/>)}</ul>
      </section>)}
    </>}
    {tab==='events' && children}
    <div className="trace-footer"><ApartmentOutlined/> {c.traceId} · {data.trace_id}</div>
  </div>;
}
