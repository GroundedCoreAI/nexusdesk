import { useEffect, useState } from 'react';
import { AttachmentLibrary } from './features/dispatch/AttachmentLibrary';
import { PaperClipOutlined, MenuOutlined, TeamOutlined, CheckSquareOutlined, FolderOpenOutlined, SettingOutlined, UserOutlined, PlusOutlined, BellOutlined } from '@ant-design/icons';
import { createRoot } from 'react-dom/client';
import brandGlyph from '../../frontend/public/images/nexusdesk-mark.png';
import '../../frontend/src/styles/typography-tokens.css';
import './style.css';
import { AuthGate } from './features/auth/AuthGate';
import authCopy from './features/auth/zh-CN.json';
import labels from './features/employees/zh-CN.json';
import { History, RecentChats } from './features/employees/History';
import { CommentOutlined, LogoutOutlined } from '@ant-design/icons';
import { EmployeeChat, EmployeeDirectory } from './features/employees/EmployeeDirectory';
import { request, type Agent, type Me } from './shared/api/client';
import { Match } from './features/dispatch/Match';
import { Materials, chatLimit, useChatPaste, type Material } from './features/dispatch/Delivery';
import { Dispatch, Teams } from './features/dispatch/Teams';
import { Recent, Task, Inbox } from './features/dispatch/Tasks';
import c from './features/dispatch/zh-CN.json';
import './features/dispatch/work.css';
import './features/employees/chat.css';

function Mark() {
  return <img className="mark" src={brandGlyph} alt="" aria-hidden="true" draggable={false}/>;
}

function App({user, signOut}: {user: Me; signOut: () => Promise<void>}) {
  const currentUserName = user.name || user.actor;
  const canChat = user.permissions.includes('runtime.run');
  const canDispatch = user.permissions.includes('team.task.submit');
  const canFiles = canDispatch || user.permissions.includes('conversation.write');
  const canControl = user.permissions.includes('team.task.control');
  const canReview = user.permissions.includes('team.task.review');
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState(false);
  async function handleSignOut() {
    setSigningOut(true);
    setSignOutError(false);
    try {
      await signOut();
    } catch {
      setSignOutError(true);
      setSigningOut(false);
    }
  }
  const [collapsed,setCollapsed] = useState(false);
  const [thread,setThread] = useState(0);
  const [recent,setRecent] = useState(0);
  const [chatAgent, setChatAgent] = useState<Agent>();
  const [path,setPath] = useState(window.location.hash);
  const [draft,setDraft] = useState('');
  const [files,setFiles] = useState<Material[]>([]);
  const [reading,setReading] = useState(false);
  const resetDraft = () => { paste.clear(); setDraft(''); setFiles([]); setReading(false); };
  const [revision,setRevision] = useState(0);
  const activityKey = JSON.stringify(['workspace-activity',user.tenant,user.business_id,user.workspace_id,user.user_id || user.actor]);
  const [latest,setLatest] = useState('');
  const [seen,setSeen] = useState(() => localStorage.getItem(activityKey) || '');
  const unread = !!latest && seen !== latest;
  const [menu,setMenu] = useState(false);
  const [activity,setActivity] = useState(false);
  const changed = () => setRevision(n => n + 1);
  useEffect(() => {
    function navigate() {
      setPath(window.location.hash);
      setReading(false);
      setActivity(false);
      setMenu(false);
      window.scrollTo(0,0);
    }
    window.addEventListener('hashchange',navigate);
    return () => window.removeEventListener('hashchange',navigate);
  },[]);
  const [route,id,task] = path.slice(2).split('/');
  const open = (next: string) => { window.location.hash = '#/' + next; };
  function chat(agent: Agent) {
    setChatAgent(agent);
    open('employee-chat/' + agent.id);
  }
  const home = !route || route === 'login';
  const [assistant, setAssistant] = useState<Agent>();
  const [launch, setLaunch] = useState(false);
  const [homeRevision, setHomeRevision] = useState(0);
  useEffect(() => {
    if (!home || !canChat) return;
    const controller = new AbortController();
    setAssistant(undefined);
    request<{agent: Pick<Agent,'id'|'name'|'published_version'> | null}>(
      '/conversations/assistant/sessions', {signal: controller.signal}
    ).then(({agent}) => {
      if (agent && !controller.signal.aborted) setAssistant({...agent, description:'', archived:false});
    }).catch(() => { /* Auto-match remains available when no assistant can be resolved. */ });
    return () => controller.abort();
  }, [home, canChat, homeRevision]);
  const paste = useChatPaste(files,setFiles,reading,setReading);
  const limit = chatLimit(draft,files);
  function startAssistant() {
    if (!assistant || !canChat || reading || !draft.trim() || limit) return;
    setChatAgent(assistant);
    setLaunch(true);
    open('assistant-chat/'+assistant.id);
  }
  const validId = (value: string) => /^[a-f0-9-]{36}$/i.test(value);

  function page() {
    const used = Array.from(draft).length;
    if (home) return <section className="start">
      <div className="hero-mark"><Mark/></div><h1>{c.home}</h1><p>{assistant ? c.assistantSubtitle : c.subtitle}</p>
      <form className="composer" onSubmit={e => {e.preventDefault(); if (assistant) startAssistant(); else open('directory');}}>
        <textarea aria-label={c.prompt} placeholder={c.prompt} onPaste={paste.onPaste} disabled={!canChat}
          onKeyDown={event => {
            if (!assistant || event.key !== 'Enter' || event.shiftKey ||
                event.nativeEvent.isComposing || event.keyCode === 229) return;
            event.preventDefault();
            if (!event.repeat) event.currentTarget.form?.requestSubmit();
          }}
          value={draft} onChange={e => {
            const value=e.target.value;
            if (!reading && /(^|\s)@$/.test(value)) {
              setDraft(value.slice(0,-1));
              open('directory');
            } else setDraft(value);
          }}/>
        {canChat && <Materials chat files={files} change={next=>{paste.clear();setFiles(next);}} reading={reading} setReading={setReading}/>}
        <small>{used} / 8000</small>
        {paste.notice && <small role="status">{paste.notice}</small>}
        {limit && <p role="alert">{limit}</p>}
        <Match assistant={assistant} clearAssistant={()=>setAssistant(undefined)} key={draft} draft={draft} chat={chat} open={open} disabled={!canChat || reading || !!limit}/>
      </form>
      {canChat && <div className="suggestions">{c.quick.map(([name,prompt]) =>
        <button key={name} onClick={() => setDraft(prompt)}>{name}</button>)}</div>}
    </section>;
    if (route === 'directory') return <section className="page">
      <h1>{c.directory}</h1>
      {draft && <p>{c.draft}</p>}
      <div className="tabs">
        <button className={!id ? 'active' : ''} onClick={() => open('directory')}><UserOutlined aria-hidden="true"/> {c.employees}</button>
        <button className={id === 'teams' ? 'active' : ''} onClick={() => open('directory/teams')}><TeamOutlined aria-hidden="true"/> {c.teams}</button>
      </div>
      {id === 'teams' ? <Teams/> : <EmployeeDirectory onSelect={chat} readOnly={!canChat}/>}
    </section>;
    if (route === 'assistant-chat' && validId(id) && canChat) return <EmployeeChat canViewPrompt={user.permissions.includes('agent.manage')}
      key={'assistant:'+id} agentId={id} assistantMode autoSend={launch}
      agent={chatAgent?.id === id ? chatAgent : undefined}
      initialFiles={launch ? files : []} initialDraft={launch ? draft : ''}
      onUpdated={()=>setRecent(v=>v+1)} onConsumed={()=>{setLaunch(false);resetDraft();}} onBack={()=>open('')}/>;
    if (route === 'employee-chat' && validId(id) && canChat) return <EmployeeChat canViewPrompt={user.permissions.includes('agent.manage')} key={id+':'+thread} onUpdated={()=>setRecent(v=>v+1)} agentId={id}
      agent={chatAgent?.id === id ? chatAgent : undefined} initialFiles={chatAgent?.id === id ? files : []} initialDraft={chatAgent?.id === id ? draft : ''}
      onConsumed={resetDraft} onBack={() => open('directory')}/>;
    if (route === 'teams' && validId(id)) return <Dispatch key={id} id={id} operator={canDispatch}
      initialFiles={files} draft={draft} changeDraft={setDraft} onCreated={() => {resetDraft(); changed();}}/>;
    if (route === 'work' && validId(id) && validId(task)) return <Task key={path} team={id} id={task} canControl={canControl} canReview={canReview} changed={changed}/>;
    if (route === 'attachments' && canFiles) return <AttachmentLibrary key={activityKey}/>;
    if (route === 'history') return <History operator={canChat}/>;
    if (route === 'inbox' || route === 'results') return <Inbox operator={canChat} key={route} results={route === 'results'}/>;
    return <section className="page"><p>{c.missing}</p><a href="#/">{c.newWork}</a></section>;
  }

  return <div className={collapsed?'workspace folded':'workspace'}>
    {menu && <button className="drawer-shade" aria-label={c.close} onClick={()=>setMenu(false)}/>}
    <aside className={menu?'sidebar opened':'sidebar'} onClick={event=>{
      if ((event.target as Element).closest('button,a')) setMenu(false);
    }}>
      <div className="brand"><Mark/><div><strong>NexusDesk</strong><span>Workspace</span></div></div>
      <button className="primary new" onClick={() => {resetDraft(); setHomeRevision(n=>n+1); open('');}}><PlusOutlined aria-hidden="true"/> {c.newWork}</button>
      <nav aria-label={c.nav}>
        <button className={['directory','teams','employee-chat'].includes(route) ? 'selected' : ''} onClick={() => open('directory')}><TeamOutlined aria-hidden="true"/> {c.directory}</button>
        <button className={route==='history'?'selected':''} onClick={()=>{setChatAgent(undefined);open('history');}}><CommentOutlined aria-hidden="true"/> {c.history}</button>
        <button className={['inbox','work'].includes(route) ? 'selected' : ''} onClick={() => open('inbox')}><CheckSquareOutlined aria-hidden="true"/> {c.inbox}</button>
        <button className={route === 'results' ? 'selected' : ''} onClick={() => open('results')}><FolderOpenOutlined aria-hidden="true"/> {c.results}</button>
        {canFiles && <button className={route==='attachments'?'selected':''} onClick={()=>open('attachments')}><PaperClipOutlined aria-hidden="true"/> {c.library}</button>}
      </nav>
      {canChat && route!=='history' && <RecentChats key={route+recent} resume={chat=>{
        setChatAgent(current=>current?.id===chat.agent_id ? current : undefined);
        setThread(v=>v+1);
        open('employee-chat/'+chat.agent_id);
      }}/>}
      <Recent key={revision} onUpdate={setLatest}/>
      <div className="sidebar-foot"><a href={import.meta.env.VITE_CONSOLE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:5173/' : '/')}><SettingOutlined aria-hidden="true"/> {c.console}</a>
        <div className="sidebar-account">
          <span className="avatar" aria-hidden="true"><UserOutlined aria-hidden="true"/></span>
          <span className="sidebar-account-name" title={currentUserName}>{currentUserName}</span>
          <button className="sidebar-sign-out" type="button" disabled={signingOut}
            aria-label={signingOut ? authCopy.loggingOut : authCopy.logout} title={signingOut ? authCopy.loggingOut : authCopy.logout}
            onClick={() => void handleSignOut()}><LogoutOutlined aria-hidden="true" /></button>
        </div>
        {signOutError && <p className="sidebar-sign-out-error" role="alert">{authCopy.logoutError}</p>}
      </div>
    </aside>
    <main className={route ? 'main' : 'main home'}>
      <button className="fold" title={collapsed?labels.expand:labels.collapse} onClick={()=>setCollapsed(!collapsed)}><MenuOutlined/></button>
      <div className="utility">
        <button className="mobile-menu" aria-expanded={menu} aria-label={c.nav} onClick={()=>setMenu(!menu)}><MenuOutlined/></button>
        <button onClick={() => setActivity(!activity)} aria-expanded={activity}><BellOutlined aria-hidden="true"/> {c.activity}{unread && <span className="ws-dot" aria-label={c.newActivity} role="status"/>}</button></div>
      {!canChat && <p className="ws-readonly">{c.readonly}</p>}
      {page()}
    </main>
    {activity && <aside className="activity panel">
      {unread && <button onClick={()=>{localStorage.setItem(activityKey,latest);setSeen(latest);}}>{c.markRead}</button>}
      <button onClick={() => setActivity(false)}>{c.close}</button>
      <Recent key={revision}/>
    </aside>}
  </div>;
}

createRoot(document.getElementById('root')!).render(
  <AuthGate>{(user, signOut) => <App user={user} signOut={signOut}/>}</AuthGate>,
);
