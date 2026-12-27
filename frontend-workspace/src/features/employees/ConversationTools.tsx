import { useState } from 'react';
import Markdown from 'react-markdown';
import gfm from 'remark-gfm';
import { request } from '../../shared/api/client';
import { useResource } from '../dispatch/api';
import c from './zh-CN.json';

interface Proposal {
  id:string;
  status:string;
  kind:string;
  expires_at:string;
  payload:{title:string;description:string};
}

export function ReviewActions({id}:{id:string}) {
  const {data,refresh,notice} = useResource<{actions:Proposal[]}>('/conversations/'+id);
  const [saving,setSaving] = useState(false);
  const [status,setStatus] = useState('');
  async function decide(action:Proposal, approve:boolean) {
    if (saving || !window.confirm(approve ? c.reviewConfirm : c.reject+'？')) return;
    setSaving(true);
    try {
      await request('/actions/'+action.id+'/decision',{method:'POST',body:JSON.stringify({approve})});
      setStatus(approve ? c.approved : c.declined);
    } catch { setStatus(c.decisionError); }
    finally { refresh(); setSaving(false); }
  }
  return <>
    {notice}
    {status && <p role="status">{status}</p>}
    {data?.actions?.filter(a=>a.kind==='create_ticket').map(a=>
      <article className="recommend review-ticket" key={a.id}>
        <strong>{a.status==='confirmed'?c.approvedDone:a.status==='rejected'?c.declined:
          a.status==='expired' || (a.status==='pending' && Date.parse(a.expires_at)<=Date.now())?c.expired:
          a.status==='pending'?c.ticket:c.unknownState} · {a.payload.title}</strong>
        <p>{a.payload.description}</p>
        {a.status==='pending' && <><p>{c.expires} {new Date(a.expires_at).toLocaleString()}</p>
        <div className="actions">
          <button disabled={saving} onClick={()=>void decide(a,false)}>{c.reject}</button>
          <button className="primary" disabled={saving || !(Date.parse(a.expires_at)>Date.now())}
            onClick={()=>void decide(a,true)}>{c.approve}</button>
        </div></>}
      </article>)}
  </>;
}

export interface AnswerProps { text:string; children?:React.ReactNode }

export function Answer({text,children}:AnswerProps) {
  const [label,setLabel] = useState(c.copy);
  async function copy() {
    try { await navigator.clipboard.writeText(text); setLabel(c.copied); }
    catch { setLabel(c.copyError); }
  }
  return <>
    <div className="rich"><Markdown remarkPlugins={[gfm]} skipHtml
      components={{img:({alt})=><span>{alt}</span>,a:({children})=><span>{children}</span>}}>{text}</Markdown></div>
    <div className="actions"><button onClick={()=>void copy()}>{label}</button>{children}</div>
  </>;
}
