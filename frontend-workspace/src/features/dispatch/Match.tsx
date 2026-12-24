import { useCallback, useEffect, useState } from 'react';
import { agentCatalog, request, type Agent } from '../../shared/api/client';
import { eligible, type TeamSummary } from './api';
import c from './zh-CN.json';

interface Candidate {
  name: string;
  summary: string;
  agent?: Agent;
  team?: string;
}

function terms(value: string) {
  const words = value.toLowerCase().match(/[\p{Script=Han}]+|[a-z0-9]+/gu) ?? [];
  return new Set(words.flatMap(word => /^[a-z0-9]/.test(word) ? [word] :
    Array.from({length: word.length - 1}, (_, i) => word.slice(i, i + 2))));
}

async function candidates() {
  const teams = await request<TeamSummary[]>('/ai-teams');
  const list: Candidate[] = teams.filter(eligible).map(t => ({
    name: t.name, team: t.id, summary: [t.description, ...t.settings.duties].filter(Boolean).join(' · '),
  }));
  for (let page = 1; ; page++) {
    const data = await agentCatalog('', page, 50);
    for (const a of data.items) {
      if (!a.archived && a.work_enabled !== false && a.published_version) {
        list.push({name:a.name, agent:a, summary:[a.profile?.job_title, a.profile?.job_description || a.description,
          ...(a.tags ?? [])].filter(Boolean).join(' · ')});
      }
    }
    if (!data.items.length || page * data.page_size >= data.total) break;
  }
  return list;
}

export interface MatchResultState {
  item: Candidate;
  hits: string[];
}

/** Auto-match lookup for the home composer; clears stale results whenever the draft changes. */
export function useMatch(draft: string, disabled: boolean) {
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [match,setMatch] = useState<MatchResultState>();
  const reset = useCallback(()=>{ setError(''); setMatch(undefined); },[draft]);
  useEffect(()=>{ reset(); },[reset]);
  async function find() {
    if (disabled || busy) return;
    setBusy(true);
    setError('');
    setMatch(undefined);
    try {
      const query = terms(draft);
      const best = (await candidates()).map(item => {
        const hits = [...terms(item.name + ' ' + item.summary)].filter(word => query.has(word));
        return {item,hits};
      }).sort((a,b) => b.hits.length - a.hits.length)[0];
      if (best?.hits.length) setMatch(best);
      else setError(c.none);
    } catch { setError(c.error); }
    finally { setBusy(false); }
  }
  return {busy,error,match,find,reset};
}

export function MatchResult({error, match, chat, open, disabled}: {
  error: string; match?: MatchResultState;
  chat:(a:Agent)=>void; open:(path:string)=>void; disabled:boolean;
}) {
  return <>
    {error && <p className="composer-note" role="status">{error}</p>}
    {match && <article className="recommend">
      <small>{c.matched} · {match.item.agent ? c.employees : c.teams}</small>
      <h2>{match.item.name}</h2><p>{match.item.summary}</p>
      <p>{c.why} · {match.hits.slice(0,6).join(' / ')}</p>
      <p>{c.expected} · {c.deliverable}</p>
      <div className="actions"><button type="button" className="primary" disabled={disabled}
        onClick={()=>match.item.agent ? chat(match.item.agent) : open('teams/'+match.item.team)}>{c.handoff}</button>
        <button type="button" onClick={()=>open('directory')}>{c.swap}</button></div>
    </article>}
  </>;
}
