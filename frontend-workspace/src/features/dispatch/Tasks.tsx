import { Links } from '../employees/WorkPanel';
import { Export } from './Export';
import { Materials, Review, saveText, type WorkTask, type Delivery } from './Delivery';
import { useEffect, useState } from 'react';
import { FileTextOutlined } from '@ant-design/icons';
import { eligible, reason, taskUrl, useMutation, useResource, type TeamDetail, type TeamTask } from './api';
import {TaskFile} from './Attachment';
import c from './zh-CN.json';

type Summary = Pick<TeamTask,'id'|'mode'|'agent_name'|'status'|'created_at'> & {
  output_preview?:string; file_count?:number; delivery?:Delivery; team_id: string; team_name: string; preview?: string; mine: boolean;
};
interface List { items: Summary[]; total: number }
const active = ({status}: Pick<TeamTask,'status'>) => ['queued','running','cancelling'].includes(status ?? '');
const polling = (list: List) => list.items.some(active);
const recentInterval = (list:List) => polling(list) ? 3500 : 30000;
const date = (value: string) => new Date(value).toLocaleString();
function State({value}: {value: string | null}) {
  return <span className={'ws-state ' + value}>{c.statuses[value as keyof typeof c.statuses] || value || c.unknown}</span>;
}

export function Recent({onUpdate}: {onUpdate?:(key:string)=>void}) {
  const {data, notice} = useResource<List>('/team-tasks?size=6', recentInterval);
  useEffect(() => {
    if (data) onUpdate?.(data.items.map(t=>[t.team_id,t.id,t.status,t.delivery].join('/')).join(','));
  },[data,onUpdate]);
  return <section className="recent"><h2>{c.recent}</h2>
    {notice}
    {data?.items.length === 0 && <p>{c.noTasks}</p>}
    {data?.items.filter(t => t.mine).map(t => <button key={t.id} onClick={() => { window.location.hash = taskUrl(t.team_id,t.id); }}>
      <FileTextOutlined/><span>{t.preview || t.team_name}</span>{t.status==='completed' && t.delivery ? <span className={'ws-state '+t.delivery}>{c.delivery[t.delivery]}</span> : <State value={t.status}/>}
    </button>)}
  </section>;
}

export function Inbox({results,operator}: {results: boolean;operator:boolean}) {
  const [page,setPage] = useState(1);
  const size = 12;
  const [status,setStatus] = useState('');
  const [delivery,setDelivery] = useState('');
  const [q,setQuery] = useState('');
  const [employee,setEmployee] = useState('');
  const [start,setStart] = useState('');
  const [end,setEnd] = useState('');
  const [search,setSearch] = useState('q=&employee=');
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const next = new URLSearchParams({q:q.trim(),employee:employee.trim()}).toString();
      if (next !== search) {setSearch(next);setPage(1);}
    },250);
    return () => window.clearTimeout(timer);
  },[q,employee,search]);
  const params = new URLSearchParams(search);
  params.set('page',String(page));
  params.set('size',String(size));
  if (results || delivery) params.set('status','completed');
  else if (status) params.set('status',status);
  if (delivery) params.set('delivery',delivery);
  if (start) params.set('start',new Date(start+'T00:00:00').toISOString());
  if (end) params.set('end',new Date(end+'T23:59:59.999').toISOString());
  const {data, notice, refresh} = useResource<List>('/team-tasks?'+params, polling);
  function filter(next:string, review='') {
    setStatus(next); setDelivery(review); setPage(1);
  }
  return <section className="page">
    <div className="actions"><h1>{results ? c.results : c.inbox}</h1><button onClick={refresh}>{c.refresh}</button></div>
    {operator && <Links results={results}/>}
    <p>{results ? c.done : c.mine}</p>
    {!results && <div className="tabs">{[
      ['', '', c.allTasks],['active','',c.active],['completed','pending',c.reviewTab],
      ['completed','approved',c.acceptTab],['completed','accepted',c.delivery.accepted],['exception','',c.exception],
    ].map(([value,review,name]) => <button key={name} className={status===value && delivery===review?'active':''}
      onClick={()=>filter(value,review)}>{name}</button>)}</div>}
    <div className="filters ws-filter">
      <label><input type="search" maxLength={128} placeholder={c.filterHint} aria-label={c.filterHint} value={q} onChange={e=>setQuery(e.target.value)}/></label>
      <label><input maxLength={128} placeholder={c.employeeFilter} aria-label={c.employeeFilter} value={employee} onChange={e=>setEmployee(e.target.value)}/></label>
      {!results && <select aria-label={c.allStates} value={status} onChange={e=>filter(e.target.value)}>
        <option value="">{c.allStates}</option>
        {Object.entries({...c.statuses,active:c.active,exception:c.exception}).filter(([key])=>!['waiting','skipped'].includes(key))
          .map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select>}
      <select aria-label={c.allDelivery} value={delivery} onChange={e=>filter(e.target.value?'completed':'',e.target.value)}>
        <option value="">{c.allDelivery}</option>
        {Object.entries(c.delivery).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select>
      <label>{c.fromDate}<input type="date" value={start} max={end} onChange={e=>{setStart(e.target.value);setPage(1);}}/></label>
      <label>{c.toDate}<input type="date" value={end} min={start} onChange={e=>{setEnd(e.target.value);setPage(1);}}/></label>
      <button onClick={()=>{filter('');setQuery('');setEmployee('');setStart('');setEnd('');setSearch('q=&employee=');}}>{c.reset}</button>
    </div>
    {start && end && start>end && <p role="alert">{c.badDates}</p>}
    {notice}
    {data && <div className="ws-box">
      <small>{data.total} {c.count}</small>
      {!data.items.length && <p>{c.noTasks}</p>}
      {data.items.filter(t => t.mine).map(t => <a className="ws-row" href={taskUrl(t.team_id,t.id)} key={t.id}>
        <div><strong>{t.preview || t.team_name}</strong>
          {results && t.output_preview && <p className="ws-excerpt">{t.output_preview}</p>}
          <p>{t.team_name} · {t.agent_name} · {c.modes[t.mode]} · {date(t.created_at)}</p>
        </div>
        {!!t.file_count && <small>{t.file_count} {c.files}</small>}
        {t.status==='completed' && t.delivery && <span className={'ws-state '+t.delivery}>{c.delivery[t.delivery]}</span>}
        <State value={t.status}/>
      </a>)}
      {(page > 1 || data.total > size) && <div className="actions">
        <button disabled={page === 1} onClick={() => setPage(page - 1)}>{c.previous}</button>
        {page} / {Math.ceil(data.total / size)}
        <button disabled={page * size >= data.total} onClick={() => setPage(page + 1)}>{c.next}</button>
      </div>}
    </div>}
  </section>;
}

type Action = keyof typeof c.actions;
function Controls({task, team, changed}: {task: TeamTask; team: string; changed: () => void}) {
  const {busy, submit, error} = useMutation(team, changed);
  const actions: Action[] = task.failure === 'cancellation_unconfirmed' ? [] :
    task.status === 'queued' || task.status === 'running' ? ['cancel'] :
    task.status === 'completed' ? ['rerun'] :
    ['failed','cancelled','timed_out'].includes(task.status || '') ? task.executor_id ? ['retry','rerun'] : ['rerun'] : [];
  function control(action: Action) {
    if (window.confirm(c.confirm[action])) void submit({action}, task.id);
  }
  if (!actions.length) return null;
  if (actions.includes('cancel')) return <><button disabled={busy} onClick={() => control('cancel')}>{c.actions.cancel}</button>{error}</>;
  return <>
    <RunAgain team={team} task={task} busy={busy} actions={actions} control={control}/>
    {error}
  </>;
}

function RunAgain({team, task, busy, actions, control}: {
  team: string; task: TeamTask; busy: boolean; actions: Action[]; control: (action: Action) => void;
}) {
  const {data, notice, refresh} = useResource<TeamDetail>('/ai-teams/' + team);
  if (!data) return notice;
  const members = task.steps.slice(0,-1).map(s => data.members.find(m => m.agent_id === s.agent_id));
  const blocked = members.find(m => m && !eligible(m));
  if (!eligible(data) || blocked || members.includes(undefined)) {
    return <p>{reason(!eligible(data) ? data.executor_block_reason : blocked?.executor_block_reason)}
      <button onClick={refresh}>{c.refresh}</button></p>;
  }
  return <>{actions.map(a => <button key={a} disabled={busy} onClick={() => control(a)}>{c.actions[a]}</button>)}</>;
}

export function Task({team, id, canControl, canReview, changed}: {team: string; id: string; canControl: boolean; canReview: boolean; changed: () => void}) {
  const {data: task, notice, refresh} = useResource<WorkTask>('/ai-teams/' + team + '/tasks/' + id, active);
  return <section className="page">
    <div className="actions"><h1>{c.detail}</h1><button onClick={refresh}>{c.refresh}</button></div>
    {notice}
    {task && <>
      <div className="actions">
        <State value={task.status}/>{task.agent_name} · {c.modes[task.mode]} · {date(task.created_at)}
        {task.previous_id && <a className="ws-link" href={taskUrl(team,task.previous_id)}>{c.previousRun}</a>}
        {canControl && <Controls task={task} team={team} changed={() => {refresh(); changed();}}/>}
      </div>
      <p>{task.id} {task.deadline_at && ' · ' + c.deadline + ' ' + date(task.deadline_at)}</p>
      <div className="ws-box ws-text">{task.content}</div>
      {task.output && <div className="ws-box">
        <div className="actions"><h2>{c.output}</h2><button onClick={() => saveText(task.id+'.txt',task.output || '')}>{c.download}</button></div>
        <Export text={task.output}/>
        <div className="ws-text">{task.output}</div>
      </div>}
      <Materials files={task.materials || []}/>
      {!!task.attachment_ids?.length && <h2>{c.materials}</h2>}
      {task.attachment_ids?.map(id=><TaskFile id={id} key={id}/>)}
      {task.failure && <p role="alert">{reason(task.failure)}</p>}
      {!!task.steps.length && <div className="ws-box">
        <h2>{c.progress} · {task.steps.filter(s => s.status === 'completed').length} / {task.steps.length}</h2>
        <progress value={task.steps.filter(s=>s.status==='completed').length} max={task.steps.length} aria-label={c.progress}/>
        {task.steps.map((s,i) => <details key={i}>
          <summary>{i+1}. {s.agent_name} · {s.instruction || c.summary} <State value={s.status}/> {s.reused && c.reused}</summary>
          <div className="ws-text">{s.error_code ? reason(s.error_code) : s.output}</div>
        </details>)}
      </div>}
      {task.status==='completed' && task.output &&
        <Review key={task.delivery} team={team} task={task} canReview={canReview} canControl={canControl} changed={()=>{refresh();changed();}}/>}
    </>}
  </section>;
}
