import { Materials, ready, attachmentIds, lengthWithFiles, type Material } from './Delivery';
import { useState } from 'react';
import { SearchOutlined, TeamOutlined } from '@ant-design/icons';
import { EntityAvatar } from '../../shared/EntityAvatar';
import { Availability, eligible, useMutation, useResource, type Assignment, type DispatchMode, type TeamDetail, type TeamSummary } from './api';
import c from './zh-CN.json';

const categories = (team: TeamSummary) => team.settings.app_ids.length ? team.settings.app_ids : [4];

export function Teams() {
  const {data, notice, refresh} = useResource<TeamSummary[]>('/ai-teams');
  const [query, setQuery] = useState('');
  const [app, setApp] = useState('');
  const teams = data?.filter(team =>
    (!app || categories(team).includes(Number(app))) &&
    [team.name, team.description, team.owner_name, team.executor_name, ...team.settings.duties]
      .join(' ').toLowerCase().includes(query.trim().toLowerCase()));
  return <>
    <div className="filters">
      <label><SearchOutlined/><input placeholder={c.search} aria-label={c.search} value={query} onChange={e => setQuery(e.target.value)}/></label>
      <select aria-label={c.all} value={app} onChange={e => setApp(e.target.value)}>
        <option value="">{c.all}</option>
        {c.apps.map((name,i) => <option value={i} key={name}>{name}</option>)}
      </select>
      <button onClick={refresh}>{c.refresh}</button>
    </div>
    {notice}
    {teams?.length === 0 && <p>{c.empty}</p>}
    <div className="cards">{teams?.map(team => <article className="ws-box ws-card" key={team.id}>
      <small>{categories(team).map(id => c.apps[id]).join(' · ')}</small>
      <h2><EntityAvatar className="ws-team-avatar" url={team.avatar_url} fallback={<TeamOutlined/>}/> {team.name}</h2>
      <p>{team.description || team.settings.duties.join(' · ')}</p>
      <div>{c.owner} · {team.owner_name || '—'}　{c.members} · {team.member_count}</div>
      <div>{c.executor} · {team.executor_name || '—'}</div>
      <Availability entry={team}/>
      <a className="ws-link" href={'#/teams/' + team.id}>{c.view} →</a>
    </article>)}</div>
  </>;
}

interface Example {
  case_id: string;
  content: string;
  mode: DispatchMode;
  timeout_minutes: number;
  assignments: Assignment[];
}

interface DispatchProps {
  initialFiles: Material[];
  id: string;
  operator: boolean;
  draft: string;
  changeDraft: (text: string) => void;
  onCreated: () => void;
}

export function Dispatch({initialFiles, id, operator, draft, changeDraft, onCreated}: DispatchProps) {
  const {data: team, notice, refresh} = useResource<TeamDetail & {demo_cases?: Example[]}>('/ai-teams/' + id);
  const [mode, setMode] = useState<DispatchMode>('single');
  const [minutes, setMinutes] = useState('60');
  const [files,setFiles] = useState<Material[]>(initialFiles);
  const [reading,setReading] = useState(false);
  const [plan, setPlan] = useState<Assignment[]>([]);
  const {busy, submit, error} = useMutation(id, onCreated);
  if (!team) return <section className="page">{notice}</section>;
  const multi = mode !== 'single';
  const limit = multi ? 5000 : 8000;
  const selected = plan.map(item => team.members.find(m => m.agent_id === item.agent_id));
  const used = Array.from(draft).length;
  const tooLong = used > limit || lengthWithFiles(draft, files) > (multi ? 192000 : 200000);
  const valid = ready(files) && !reading && operator && eligible(team) && draft.trim() && !tooLong &&
    (!multi || (plan.length && plan.every((item,i) => item.instruction.trim() && selected[i] && eligible(selected[i]))));
  function toggle(agent_id: string, checked: boolean) {
    setPlan(checked ? [...plan, {agent_id, instruction: ''}] : plan.filter(a => a.agent_id !== agent_id));
  }
  return <section className="page">
    <a className="ws-link" href="#/directory/teams">← {c.back}</a>
    <div className="actions"><h1><EntityAvatar className="ws-team-avatar ws-team-avatar-lg" url={team.avatar_url} fallback={<TeamOutlined/>}/>{team.name}</h1><button disabled={busy} onClick={refresh}>{c.refresh}</button></div>
    <p>{team.description} {team.settings.duties.join(' · ')}</p>
    <p>{c.owner} · {team.owner_name || '—'}　{c.executor} · {team.executor_name}　<Availability entry={team}/></p>
    {team.demo_cases?.length && <div className="ws-box">
      <h2>{c.examples}</h2>
      <p>{team.members.some(member => !member.published_version) ? c.pending : c.exampleHint}</p>
      <div className="actions">{team.demo_cases.map(example =>
        <button type="button" key={example.case_id} disabled={!operator || busy || reading}
          onClick={() => {
            if ((draft.trim() || plan.length || files.length) && !window.confirm(c.replaceDraft)) return;
            setFiles([]);
            changeDraft(example.content);
            setMode(example.mode);
            setMinutes(String(example.timeout_minutes));
            setPlan(example.assignments);
          }}>
          {example.case_id} · {c.modes[example.mode]}
        </button>
      )}</div>
    </div>}
    <form onSubmit={e => {
      e.preventDefault();
      if (!valid || busy) return;
      void submit({materials: [], attachment_ids: attachmentIds(files), content: draft.trim(), team_revision: team.revision, timeout_minutes: Number(minutes), mode,
        assignments: multi ? plan.map(a => ({...a, instruction: a.instruction.trim()})) : []});
    }}>
      <fieldset disabled={busy || !operator} className="ws-form">
        <div className="actions">
          <label>{c.mode} <select value={mode} onChange={e => setMode(e.target.value as DispatchMode)}>
            {Object.entries(c.modes).map(([key,name]) => <option key={key} value={key}>{name}</option>)}
          </select></label>
          <label>{c.timeout} <input type="number" required min={1} max={1440} value={minutes} onChange={e => setMinutes(e.target.value)}/></label>
        </div>
        <h2>{c.members}</h2>
        {multi && <p>{mode === 'serial' ? c.serialHint : c.parallelHint} {c.limit}</p>}
        {team.members.map(member => {
          const index = plan.findIndex(item => item.agent_id === member.agent_id);
          return <label key={member.agent_id} className="ws-row">
            {multi && <input type="checkbox" checked={index >= 0}
              disabled={index < 0 && (!eligible(member) || plan.length >= 10)}
              onChange={e => toggle(member.agent_id, e.target.checked)}/>}
            <EntityAvatar className="ws-member-avatar" url={member.avatar_url} fallback={Array.from(member.name || '?')[0]} />
            <strong>{member.name}</strong><span>{member.role} · {member.responsibility}</span><Availability entry={member}/>
          </label>;
        })}
        {multi && plan.map((item,i) => <label key={item.agent_id} className="ws-row">
          {i + 1}. {selected[i]?.name || item.agent_id}
          <input type="text" placeholder={c.instruction} value={item.instruction} maxLength={1000}
            onChange={e => setPlan(plan.map(a => a === item ? {...a, instruction: e.target.value} : a))}/>
          <button type="button" aria-label={c.remove} onClick={() => toggle(item.agent_id,false)}>×</button>
        </label>)}
        <Materials team files={files} change={setFiles} reading={reading} setReading={setReading}/>
        {tooLong && <p role="alert">{c.tooLong}</p>}
        <div className="composer">
          <textarea aria-label={c.prompt} placeholder={c.prompt} maxLength={limit} value={draft} onChange={e => changeDraft(e.target.value)}/>
          <div className="composer-tools"><span>{used} / {limit}</span>
            <button className="primary send" disabled={!valid}>{busy ? c.busy : c.submit}</button>
          </div>
        </div>
      </fieldset>
      {error}
    </form>
  </section>;
}
