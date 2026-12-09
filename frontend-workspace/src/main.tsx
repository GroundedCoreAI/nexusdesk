import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ApartmentOutlined, ArrowLeftOutlined, ArrowRightOutlined, BarChartOutlined, BellOutlined, CheckCircleOutlined, CheckSquareOutlined, CodeOutlined, CommentOutlined, DatabaseOutlined, DownloadOutlined, FileDoneOutlined, FileTextOutlined, FolderOpenOutlined, PlusOutlined, SafetyCertificateOutlined, SearchOutlined, SendOutlined, SettingOutlined, ShoppingCartOutlined, TeamOutlined, ThunderboltOutlined, UserOutlined } from '@ant-design/icons';
import brandGlyph from '../../frontend/public/images/nexusdesk-mark.png';
import '../../frontend/src/styles/typography-tokens.css';
import './style.css';
import { AuthGate } from './features/auth/AuthGate';
import authCopy from './features/auth/zh-CN.json';
import { LogoutOutlined } from '@ant-design/icons';
import { EmployeeChat, EmployeeDirectory } from './features/employees/EmployeeDirectory';
import type { Agent } from './shared/api/client';

const people = [
  { name:'AI 法务顾问', role:'法务', description:'合同审查、合规风险识别与法律条款解读。', icon:SafetyCertificateOutlined, color:'#095dff' },
  { name:'财务助手', role:'财务', description:'费用审核、财务对账、报表生成与规则咨询。', icon:DatabaseOutlined, color:'#7541e0' },
  { name:'经营分析师', role:'分析', description:'经营数据分析、业务诊断与趋势洞察。', icon:BarChartOutlined, color:'#009779' },
  { name:'采购专员', role:'采购', description:'采购需求处理、供应商对比与采购跟进。', icon:ShoppingCartOutlined, color:'#e46917' },
  { name:'人力助手', role:'人力', description:'招聘支持、员工信息查询与政策解读。', icon:TeamOutlined, color:'#095dff' },
  { name:'研发助手', role:'研发', description:'研发资料检索、技术方案梳理与知识沉淀。', icon:CodeOutlined, color:'#7541e0' },
];
const teams = [
  { name:'合同审查团队',role:'法务',description:'协同完成合同条款审查、合规检查与交付复核。',icon:TeamOutlined,color:'#095dff' },
  { name:'经营分析团队',role:'分析',description:'汇总经营数据、定位指标变化并提出建议。',icon:ApartmentOutlined,color:'#009779' },
];
const artifacts = [
  { name:'合同风险清单.md', text:'合同风险清单\n\n1. 验收标准需量化。\n2. 付款节点需与验收关联。\n3. 补充延期交付与争议处理条款。', type:'Markdown' },
  { name:'合同修改建议.txt', text:'合同修改建议\n\n建议补充验收清单、付款条件及延期责任。',type:'文本' },
];
const quick = [
  {title:'审核采购合同', prompt:'请帮我审核这份采购合同，识别风险并给出修改建议。', icon:FileDoneOutlined},
  {title:'生成经营简报', prompt:'请根据本周经营数据生成一份简报。', icon:BarChartOutlined},
  {title:'汇总客户反馈', prompt:'请汇总近期客户反馈，并整理主要问题。', icon:CommentOutlined},
];
type Phase = 'match'|'review'|'delivered'|'accepted';
type Work = {id:string; title:string; prompt:string; files:string[]; executor:string; phase:Phase; notes:{text:string;files:string[]}[]};
const seed:Work[] = [
  {id:'contract',title:'采购合同审核',prompt:quick[0].prompt,files:['采购合同.docx'],executor:teams[0].name,phase:'review',notes:[]},
  {id:'brief',title:'本周经营简报',prompt:quick[1].prompt,files:[],executor:teams[1].name,phase:'accepted',notes:[]},
  {id:'feedback',title:'客户反馈汇总',prompt:quick[2].prompt,files:[],executor:people[2].name,phase:'match',notes:[]},
];
const stateLabels: Record<Phase,string> = {match:'待委派',review:'待审核',delivered:'待验收',accepted:'已完成'};
const currentPath = () => window.location.hash.slice(1) || '/';
const isContract = (work: Work) => /合同/.test(work.prompt);
const results = (work:Work) => isContract(work) ? artifacts : [{name:work.title+'.txt',type:'文本',text:work.title+'\n\n来源：'+work.executor+'\n此文件为静态工作站示例交付。'}];
function Mark() {
  return <img className="mark" src={brandGlyph} alt="" aria-hidden="true" draggable={false}/>;
}
function Badge({phase}:{phase:Phase}){return <span className={'badge '+phase}>{stateLabels[phase]}</span>;}

function App({ currentUserName, signOut }: { currentUserName: string; signOut: () => Promise<void> }){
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
  const [chatAgent, setChatAgent] = useState<Agent>();
  const [path,setPath]=useState(currentPath);
  useEffect(()=>{const route=()=>setPath(currentPath());window.addEventListener('hashchange',route);return()=>window.removeEventListener('hashchange',route);},[]);
  const go=(next:string)=>{window.location.hash=next;};
  const [works,setWorks]=useState(seed);
  const [draft,setDraft]=useState('');
  const [files,setFiles]=useState<string[]>([]);
  const [executor,setExecutor]=useState('');
  const [activity,setActivity]=useState(false);
  const [directory,setDirectory]=useState(false);
  const [queue,setQueue]=useState('待审核');
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState('');
  const [preview,setPreview]=useState<{name:string;text:string}>();
  const [mobileNav,setMobileNav]=useState(false);
  const fileInput=useRef<HTMLInputElement>(null);
  const [,route,id]=path.split('/');
  const work=route==='work'?works.find(item=>item.id===id):undefined;
  const compactHeader = Boolean(work) || ['directory', 'employee-chat', 'inbox', 'results'].includes(route);
  const teamProfile=route==='teams';
  const profile=route==='people'||teamProfile?(teamProfile?teams:people)[Number(id)]:undefined;
  const count=works.filter(item=>item.phase==='review').length;
  const open=(next:string)=>{setSearch('');setFilter('');setMobileNav(false);go(next);};
  const selectExecutor=(name:string)=>{setExecutor(name);setDraft('');setFiles([]);open('/');};
  const update=(workId:string,change:Partial<Work>)=>setWorks(all=>all.map(item=>item.id===workId?{...item,...change}:item));
  const submit=()=>{
    const prompt=draft.trim();
    if(!prompt&&!files.length)return;
    if(work){update(work.id,{notes:[...work.notes,{text:prompt,files}]});}
    else {
      const id=crypto.randomUUID();
      const matched=executor || (/合同|法务/.test(prompt)?people[0].name:/经营|数据|反馈/.test(prompt)?teams[1].name:/财务|报销/.test(prompt)?people[1].name:people[2].name);
      setWorks(all=>[{id,title:/合同/.test(prompt)?'采购合同审核':prompt.slice(0,20)||files[0],prompt,files,executor:matched,phase:'match',notes:[]},...all]);
      open('/work/'+id);
    }
    setDraft('');setFiles([]);setExecutor('');
  };
  const fileDownload=(file:{name:string;text:string})=>{
    const url=URL.createObjectURL(new Blob([file.text],{type:'text/plain;charset=utf-8'}));
    const link=document.createElement('a');link.href=url;link.download=file.name;link.click();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  const chooser=(value:string,onChange:(value:string)=>void,placeholder:string)=><select aria-label={placeholder} value={value} onChange={event=>onChange(event.target.value)}><option value="">{placeholder}</option><optgroup label="AI 员工">{people.map(item=><option key={item.name}>{item.name}</option>)}</optgroup><optgroup label="AI 团队">{teams.map(item=><option key={item.name}>{item.name}</option>)}</optgroup></select>;
  const composer=<form className="composer" onSubmit={event=>{event.preventDefault();submit();}}>
    <textarea aria-label="工作需求" placeholder={work?'输入补充要求，或上传文件…':'今天要完成什么？'} value={draft} onChange={event=>setDraft(event.target.value)} onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();submit();}}}/>
    {!!files.length&&<div className="attachments">{files.map(file=><button key={file} type="button" onClick={()=>setFiles(all=>all.filter(name=>name!==file))}><FileTextOutlined/> {file} ×</button>)}</div>}
    <div className="composer-tools"><input ref={fileInput} type="file" multiple hidden onChange={event=>{const names=Array.from(event.currentTarget.files??[],file=>file.name);setFiles(all=>Array.from(new Set([...all,...names])));event.currentTarget.value='';}}/><button type="button" aria-label="添加附件" onClick={()=>fileInput.current?.click()}><PlusOutlined/></button>
      {!work&&<>{chooser(executor,setExecutor,'@ 员工或团队')}<button type="button" onClick={()=>setExecutor('')} aria-pressed={!executor}><ThunderboltOutlined/> 自动匹配</button></>}
      <button className="primary send" type="submit" aria-label="发送" disabled={!draft.trim()&&!files.length}><SendOutlined/></button></div>
  </form>;
  function filesView(item:Work){return results(item).map(file=><div className="file-row" key={file.name}><FileTextOutlined/><strong>{file.name}</strong><button onClick={()=>setPreview(file)}>预览</button><button onClick={()=>fileDownload(file)}><DownloadOutlined/> 下载</button></div>);}
  return <div className="workspace">
    <aside className={mobileNav?'sidebar opened':'sidebar'}>
      <div className="brand"><Mark/><div><strong>NexusDesk</strong><span>Workspace</span></div></div>
      <button className="primary new" onClick={()=>{setDraft('');setFiles([]);setExecutor('');open('/');}}><PlusOutlined/> 新建工作</button>
      <nav aria-label="工作站导航">
        <button className={['directory','employee-chat','people','teams'].includes(route)?'selected':''} onClick={()=>open('/directory')}><TeamOutlined/> AI 员工与团队</button>
        <button className={route==='inbox'?'selected':''} onClick={()=>open('/inbox')}><CheckSquareOutlined/> 我的工作 {count>0&&<span className="number">{count}</span>}</button>
        <button className={route==='results'?'selected':''} onClick={()=>open('/results')}><FolderOpenOutlined/> 工作成果</button>
      </nav>
      <section className="recent"><h2>最近工作</h2>{works.slice(0,7).map(item=><button key={item.id} className={item===work?'selected':''} onClick={()=>open('/work/'+item.id)}><FileTextOutlined/><span>{item.title}</span>{item.phase==='review'&&<Badge phase="review"/>}</button>)}</section>
      <div className="sidebar-foot"><a href={import.meta.env.VITE_CONSOLE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:5173/' : '/')}><SettingOutlined/> 进入管理端</a>
        <div className="sidebar-account">
          <span className="avatar" aria-hidden="true"><UserOutlined/></span>
          <span className="sidebar-account-name" title={currentUserName}>{currentUserName}</span>
          <button className="sidebar-sign-out" type="button" disabled={signingOut}
            aria-label={signingOut ? authCopy.loggingOut : authCopy.logout} title={signingOut ? authCopy.loggingOut : authCopy.logout}
            onClick={() => void handleSignOut()}><LogoutOutlined aria-hidden="true" /></button>
        </div>
        {signOutError && <p className="sidebar-sign-out-error" role="alert">{authCopy.logoutError}</p>}
      </div>
    </aside>
    <main className={compactHeader ? 'main compact-header' : route ? 'main' : 'main home'}>
      <div className="utility"><button className="mobile-menu" onClick={()=>setMobileNav(!mobileNav)} aria-label="切换导航">☰</button><button onClick={()=>setActivity(!activity)} aria-expanded={activity}><BellOutlined/> 工作动态</button></div>
      {!route&&<section className="start"><div className="hero-mark"><Mark/></div><h1>我的工作助手</h1><p>把工作交给合适的 AI 员工或团队。</p>{composer}<div className="suggestions">{quick.map(({title,prompt,icon:Icon})=><button key={title} onClick={()=>setDraft(prompt)}><Icon/> {title}</button>)}</div></section>}
      {work&&<section className="conversation"><header><CommentOutlined/><h1>对话</h1><Badge phase={work.phase}/></header><div className="messages">
        <div className="message"><span className="avatar">王</span><div><strong>王浩</strong><p>{work.prompt}</p>{work.files.map(file=><div className="attachment" key={file}><FileTextOutlined/> {file}</div>)}</div></div>
        <div className="message"><span className="avatar"><ThunderboltOutlined/></span><div><strong>NexusDesk</strong><p>{work.phase==='match'?'已根据工作目标匹配合适的执行者。':work.phase==='review'?'内部审核已完成，下一步需要你确认。':'工作已完成，交付物已回到这条对话。'}</p>
          <article className="panel action-card">
            {work.phase==='match'&&<><div className="card-heading"><span className="avatar"><SafetyCertificateOutlined/></span><div><h2>{work.executor}</h2><small>{isContract(work)?'合同审核 · 风险识别 · 合规建议':'需求分析 · 任务处理 · 成果整理'}</small></div><span className="badge match">尚未委派</span></div><div className="match-grid"><div><h3>匹配原因</h3><p><CheckCircleOutlined/> 岗位能力与当前任务匹配</p><p><CheckCircleOutlined/> 可按要求整理并交付结果</p></div><div><h3>预计交付成果</h3>{results(work).map(file=><p className="output" key={file.name}><FileTextOutlined/> {file.name}</p>)}</div></div><div className="actions"><button className="primary" onClick={()=>update(work.id,{phase:isContract(work)?'review':'delivered'})}><SendOutlined/> 确认委派</button>{chooser('',value=>{if(value)update(work.id,{executor:value});},'更换执行者')}</div></>}
            {work.phase==='review'&&<><div className="progress"><CheckCircleOutlined/> 条款提取完成 <CheckCircleOutlined/> 风险检查完成 <Badge phase="review"/></div><h2>发送修订稿给供应商</h2><dl><dt>执行者</dt><dd>{work.executor}</dd><dt>收件人</dt><dd>供应商采购联系人</dd><dt>附件</dt><dd>采购合同修订稿 v2.docx</dd><dt>消息摘要</dt><dd>请查阅合同修订建议，并反馈对验收和付款条款的意见。</dd></dl><div className="actions"><button className="primary" onClick={()=>update(work.id,{phase:'delivered'})}>批准发送</button><button onClick={()=>{update(work.id,{phase:'match'});setDraft('请按以下要求修改：');}}>退回修改</button></div><small>静态演示，批准仅推进预览状态。</small></>}
            {['delivered','accepted'].includes(work.phase)&&<><h2>成果交付</h2><p>{isContract(work)?'已整理 3 项需要关注的合同条款。':'已生成工作结果。'}</p>{filesView(work)}{work.phase==='delivered'&&<div className="actions"><button className="primary" onClick={()=>update(work.id,{phase:'accepted'})}>确认验收</button><button onClick={()=>setDraft('请修改交付结果：')}>要求修改</button></div>}</>}
          </article></div></div>
        {work.notes.map((note,index)=><div className="message" key={index}><span className="avatar">王</span><div><strong>王浩</strong>{note.text&&<p>{note.text}</p>}{note.files.map(file=><div className="attachment" key={file}><FileTextOutlined/> {file}</div>)}</div></div>)}
      </div>{composer}</section>}
      {route==='directory'&&<section className="page"><h1>AI 员工与团队</h1><p>发现适合业务场景的 AI 员工与团队。</p><div className="tabs"><button className={!directory?'active':''} onClick={()=>{setDirectory(false);setFilter('');}}><UserOutlined/> AI 员工</button><button className={directory?'active':''} onClick={()=>{setDirectory(true);setFilter('');}}><TeamOutlined/> AI 团队</button></div>{!directory ? <EmployeeDirectory onSelect={agent => { setChatAgent(agent); open('/employee-chat/' + agent.id); }} /> : <><div className="filters"><label><SearchOutlined/><input aria-label="搜索员工与团队" placeholder="搜索名称、岗位或能力…" value={search} onChange={event=>setSearch(event.target.value)}/></label><select aria-label="岗位角色" value={filter} onChange={event=>setFilter(event.target.value)}><option value="">岗位角色：全部</option>{Array.from(new Set((directory?teams:people).map(item=>item.role))).map(role=><option key={role}>{role}</option>)}</select></div><div className="cards">{(directory?teams:people).map((item,index)=>({item,index})).filter(({item})=>(!filter||item.role===filter)&&(item.name+item.role+item.description).includes(search.trim())).map(({item,index})=><article className="panel person" key={item.name}><span className="avatar" style={{color:item.color,background:item.color+'18'}}><item.icon/></span><div><button className="text heading" onClick={()=>open((directory?'/teams/':'/people/')+index)}>{item.name}</button><p>{item.description}</p></div><footer><span className="available">● 可用 · 在线</span><button className="primary" onClick={()=>selectExecutor(item.name)}>开始工作</button></footer></article>)}</div></>}</section>}
      {route==='employee-chat'&&id&&<EmployeeChat key={id} agentId={id} agentName={chatAgent?.id===id?chatAgent.name:undefined} onBack={()=>open('/directory')}/>}
      {profile&&<section className="page"><button className="text" onClick={()=>{setDirectory(teamProfile);open('/directory');}}><ArrowLeftOutlined/> AI 员工与团队</button><article className="panel profile"><span className="avatar" style={{color:profile.color,background:profile.color+'18'}}><profile.icon/></span><div><h1>{profile.name}</h1><p>{profile.description}</p><span className="available">● 可用</span></div><button className="primary" onClick={()=>selectExecutor(profile.name)}>{teamProfile?'委派工作':'开始对话'}</button></article><div className="profile-grid"><article className="panel"><h2>{teamProfile?'团队能做什么':'擅长的工作'}</h2><p>{profile.description}</p></article><article className="panel"><h2>{teamProfile?'成员分工':'需要的资料'}</h2><p>{teamProfile?(id==='0'?'法务顾问审查条款，合规专员评估风险，审核主管复核成果。':'数据分析师整理指标，业务专员验证结论，团队主管复核简报。'):'任务目标、期望时间及相关业务附件。'}</p></article><article className="panel"><h2>{teamProfile?'交付成果':'示例交付物'}</h2><p>{profile.role==='法务'?'合同风险清单、合同修改建议':'分析摘要、问题清单和行动建议'}</p></article></div></section>}
      {route==='inbox'&&<section className="page"><h1><CheckSquareOutlined/> 我的工作</h1><div className="tabs">{['待审核','进行中','已完成','异常'].map(status=><button key={status} className={queue===status?'active':''} onClick={()=>setQueue(status)}>{status}{status==='待审核'?' ('+count+')':''}</button>)}</div><div className="filters"><label><SearchOutlined/><input aria-label="搜索工作" placeholder="搜索工作（如合同、简报、客户）" value={search} onChange={event=>setSearch(event.target.value)}/></label></div><div className="table-wrap"><table><thead><tr>{['工作名称','执行团队 / 员工','状态','操作'].map(label=><th key={label}>{label}</th>)}</tr></thead><tbody>{works.filter(item=>item.title.includes(search.trim())&&(queue==='待审核'?item.phase==='review':queue==='已完成'?['delivered','accepted'].includes(item.phase):queue==='进行中'?item.phase==='match':false)).map(item=><tr key={item.id}><td><FileTextOutlined/> {item.title}</td><td>{item.executor}</td><td><Badge phase={item.phase}/></td><td><button onClick={()=>open('/work/'+item.id)}>返回对话</button></td></tr>)}</tbody></table></div></section>}
      {route==='results'&&<section className="page"><h1><FolderOpenOutlined/> 工作成果</h1><p>预览、下载交付物，或回到来源对话。</p><div className="filters"><label><SearchOutlined/><input aria-label="搜索成果" placeholder="搜索文件或来源任务" value={search} onChange={event=>setSearch(event.target.value)}/></label><select aria-label="文件类型" value={filter} onChange={event=>setFilter(event.target.value)}><option value="">全部类型</option><option>Markdown</option><option>文本</option></select></div><div className="table-wrap"><table><thead><tr>{['文件','来源任务','交付时间','操作'].map(label=><th key={label}>{label}</th>)}</tr></thead><tbody>{works.filter(item=>['delivered','accepted'].includes(item.phase)).flatMap(item=>results(item).filter(file=>(!filter||file.type===filter)&&(file.name+item.title).includes(search.trim())).map(file=><tr key={item.id+file.name}><td><FileTextOutlined/> {file.name}</td><td><button className="text" onClick={()=>open('/work/'+item.id)}>{item.title}</button></td><td>今天</td><td><button onClick={()=>setPreview(file)}>预览</button> <button onClick={()=>fileDownload(file)}>下载</button></td></tr>))}</tbody></table></div></section>}
      {route&&!work&&!profile&&!['directory','employee-chat','inbox','results'].includes(route)&&<section className="page"><h1>工作内容不存在</h1><button onClick={()=>open('/')}>返回工作助手 <ArrowRightOutlined/></button></section>}
    </main>
    {activity&&<aside className="activity panel"><div className="card-heading"><h2>工作动态</h2><button aria-label="关闭工作动态" onClick={()=>setActivity(false)}>×</button></div>{works.map(item=><button key={item.id} onClick={()=>{open('/work/'+item.id);setActivity(false);}}>{item.title} <Badge phase={item.phase}/></button>)}</aside>}
    {preview&&<Preview file={preview} onClose={()=>setPreview(undefined)} onDownload={()=>fileDownload(preview)}/>}
  </div>;
}

function Preview({file,onClose,onDownload}:{file:{name:string;text:string};onClose:()=>void;onDownload:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useEffect(()=>{dialog.current?.showModal();},[]);
  return <dialog ref={dialog} onCancel={onClose} aria-label={file.name}><h2>{file.name}</h2><pre>{file.text}</pre><div className="actions"><button onClick={onClose}>关闭</button><button className="primary" onClick={onDownload}>下载</button></div></dialog>;
}

createRoot(document.getElementById('root')!).render(
  <AuthGate>{(current, signOut) => <App currentUserName={current.name || current.actor} signOut={signOut} />}</AuthGate>,
);
