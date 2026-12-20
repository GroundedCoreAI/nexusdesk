import labels from './zh-CN.json';
import { useState } from 'react';
import { useResource } from '../dispatch/api';
import { storeConversation } from '../../shared/api/client';
import c from '../dispatch/zh-CN.json';

interface Chat {
  id:string; agent_id:string; agent_name:string; updated_at:string;
  title?:string; preview?:string; mode:string;
}

export function History({operator}:{operator:boolean}) {
  const [page,setPage]=useState(1);
  const {data,notice,refresh}=useResource<{items:Chat[];total:number}>(
    '/conversations?workspace_history=true&page_size=12&page='+page);
  return <section className="page">
    <div className="actions"><h1>{c.history}</h1><button onClick={refresh}>{c.refresh}</button></div>
    {notice}
    {data && <div className="ws-box">
      {!data.items.length && <p>{c.noChats}</p>}
      {data.items.map(chat=><div className="ws-row" key={chat.id}>
        <div><strong>{chat.agent_name}</strong> · {new Date(chat.updated_at).toLocaleString()}
          <p>{chat.title || chat.preview || chat.id}</p></div>
        <button disabled={!operator} onClick={()=>{
          storeConversation({id:chat.id,agentId:chat.agent_id,agentName:chat.agent_name});
          window.location.hash='#/employee-chat/'+chat.agent_id;
        }}>{c.resume}</button>
      </div>)}
      {data.total>12 && <div className="actions">
        <button disabled={page===1} onClick={()=>setPage(page-1)}>{c.previous}</button>
        {page} / {Math.ceil(data.total/12)}
        <button disabled={page*12>=data.total} onClick={()=>setPage(page+1)}>{c.next}</button>
      </div>}
    </div>}
  </section>;
}

export interface RecentChatsProps { resume:(chat:Chat)=>void }

export function RecentChats({resume}:RecentChatsProps) {
  const {data}=useResource<{items:Chat[]}>('/conversations?workspace_history=true&page_size=10&page=1');
  if (!data?.items?.length) return null;
  const latest = new Map<string, Chat>();
  for (const chat of data.items) {
    const previous = latest.get(chat.id);
    if (!previous || Date.parse(chat.updated_at) > Date.parse(previous.updated_at)) {
      latest.set(chat.id, chat);
    }
  }
  const chats = [...latest.values()]
    .sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at))
    .slice(0, 10);
  return <section className="recent chat-list">
    <h2>{labels.recent}</h2>
    {chats.map(chat=><button key={chat.id} title={chat.agent_name} onClick={()=>{
      storeConversation({id:chat.id,agentId:chat.agent_id,agentName:chat.agent_name});
      resume(chat);
    }}><span>{chat.title || chat.preview || chat.agent_name}</span></button>)}
  </section>;
}
