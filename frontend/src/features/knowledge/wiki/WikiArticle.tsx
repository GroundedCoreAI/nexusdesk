import { useState } from 'react';
import { Alert, Button, Drawer, Input, Modal, Spin, Tag } from 'antd';
import { ArrowRightOutlined, EditOutlined, FileTextOutlined } from '@ant-design/icons';
import Markdown from 'react-markdown';
import gfm from 'remark-gfm';
import { t } from '../../../i18n';
import { post, put } from '../../../shared/api/client';
import { useAction, useResource } from '../../../shared/components/ui';
import type { Article, WikiRow } from './wikiApi';

export interface WikiArticleProps {
  root:string; row:WikiRow; rows:WikiRow[]; manage:boolean; publish:boolean; generation:number;
  refresh:()=>void; select:(id:string)=>void;
}

interface BodyProps { page:Article; rows?:WikiRow[]; select?:(id:string)=>void }
function Body({page,rows=[],select}:BodyProps) {
  const heading='# '+page.title+'\n';
  let text=page.body; while (text.startsWith(heading)) text=text.slice(heading.length).trimStart();
  const linked=text.replace(/\[\[([^\]\n]{1,180})\]\]/g,(raw:string,title:string)=>{
    const matches=rows.filter(row=>row.title===title);
    return matches.length===1 ? '['+title+'](#wiki-'+matches[0].id+')' : raw;
  });
  return <Markdown remarkPlugins={[gfm]} components={{img:()=>null,a:({children,href})=>{
    const target=rows.find(row=>'#wiki-'+row.id===href);
    return target&&select?<Button type="link" size="small" onClick={()=>select(target.id)}>{children}</Button>:<span>{children}</span>;
  }}}>
    {linked}
  </Markdown>;
}

function Decisions({page}:{page:Article}) {
  return <>
    {page.valid_until&&<Tag color={page.expired?'red':'default'}>{t(page.expired?'wiki.kind.expired':'wiki.until')} · {page.valid_until}</Tag>}
    {page.reviews?.map(r=><p key={r.action} style={{overflowWrap:'anywhere'}}>
      <Tag color={r.action==='publish'?'green':'orange'}>{t('wiki.decision.'+r.action)}</Tag>
      {r.actor} · {new Date(r.created_at).toLocaleString()} {r.reason}
    </p>)}
  </>;
}

export function WikiArticle({root,row,rows,manage,publish,generation,refresh,select}:WikiArticleProps) {
  const base=root+'/pages/'+row.id;
  const page=useResource<Article>(base+(manage?'/draft':''),30000);
  const [panel,show]=useState('');
  const [editing,edit]=useState<Article|null>(null);
  const [version,choose]=useState(0);
  const [reason,setReason]=useState('');
  function review(name:string,v:number) {
    choose(v);setReason('');show(name);
  }
  const versions=useResource<WikiRow[]>(panel==='history'?base+'/versions':null);
  const previous=useResource<Article>(panel==='history'&&version?base+'/versions/'+version:null);
  const action=useAction();
  const p=page.data;
  if(page.error) return <Alert type="error" title={page.error} action={<Button onClick={refresh}>{t('刷新')}</Button>}/>;
  if(!p) return <Spin className="wk-loader"/>;
  function related(label:string,items:WikiRow[]) {
    return <section><strong>{t(label)} · {items.length}</strong>
      {!items.length && <p>{t('wiki.none')}</p>}
      {items.map(item=><button key={item.id} onClick={()=>select(item.id)}><ArrowRightOutlined/>{item.title}</button>)}</section>;
  }
  const pending=!p.published&&!p.reviews?.length;
  const source=p.previews.find(s=>s.chunk_id===panel);
  const others=rows.filter(r=>r.id!==row.id);
  return <>
    <article>
      <header><Tag color={p.published?'green':'gold'}>{t(p.published?'已发布':'草稿')} · v{p.version}</Tag>
        {manage && <div>
          <Button type="text" icon={<EditOutlined/>} onClick={()=>edit(p)}>{t('wiki.edit')}</Button>
          {publish&&p.live_version&&<Button danger type="text" onClick={()=>review('withdraw',p.live_version!.version)}>{t('wiki.decision.withdraw')} v{p.live_version.version}</Button>}
          {publish&&pending&&<Button onClick={()=>review('return',p.version)}>{t('wiki.decision.return')}</Button>}
          {publish&&pending&&!p.expired && <Button type="primary" onClick={()=>{choose(p.version);show('publish');}}>{t('发布')}</Button>}
        </div>}
      </header>
      <h1>{p.title}</h1><small>{new Date(p.created_at).toLocaleString()}</small>
      <Decisions page={p}/>
      <Body page={p} rows={others} select={select}/>
      {action.error && <Alert type="error" title={action.error} action={<Button onClick={refresh}>{t('刷新')}</Button>}/>}
    </article>
    <aside>
      {manage && <Button type="link" onClick={()=>{choose(0);show('history');}}>{t('版本历史')}</Button>}
      <section><strong>{t('wiki.refs')} · {p.previews.length}</strong>
        {p.previews.map((s,i)=><button key={s.chunk_id} onClick={()=>show(s.chunk_id)}>
          <FileTextOutlined/>[{i+1}] {t('wiki.chunk {{num}}',{num:s.ordinal+1})} · v{p.sources.find(r=>r.chunk_id===s.chunk_id)?.published_version}
        </button>)}
      </section>
      {related('wiki.links',others.filter(other=>row.links?.includes(other.title)))}
      {related('wiki.back',others.filter(other=>other.links?.includes(row.title)))}
    </aside>
    <Modal open={!!editing} title={t('wiki.edit')} width={760} onCancel={()=>edit(null)} okText={t('wiki.save')}
      confirmLoading={action.busy} okButtonProps={{disabled:!editing?.title.trim()||!editing.body.trim()}}
      onOk={()=>{if(editing) void action.run(async()=>{
        await put(base+'/draft',{generation,expected_version:editing.version,title:editing.title,body:editing.body,sources:editing.sources,valid_until:editing.valid_until||null});
        edit(null);refresh();
      });}}>
      <Input aria-label={t('标题')} maxLength={180} value={editing?.title} onChange={e=>editing&&edit({...editing,title:e.target.value})}/>
      <label>{t('wiki.until')}<Input type="date" value={editing?.valid_until??''} onChange={e=>editing&&edit({...editing,valid_until:e.target.value})}/></label>
      <p>{t('wiki.linkNote')}</p>
      <Input.TextArea rows={14} maxLength={100000} value={editing?.body} onChange={e=>editing&&edit({...editing,body:e.target.value})}/>
      {action.error && <Alert type="error" title={action.error}/>}
    </Modal>
    <Modal open={panel==='return'||panel==='withdraw'} title={t(panel==='return'?'wiki.decision.return':'wiki.decision.withdraw')+' · v'+version}
      onCancel={()=>show('')} confirmLoading={action.busy} okButtonProps={{danger:true,disabled:!reason.trim()}}
      onOk={()=>void action.run(async()=>{
        await post(base+'/review',{generation,expected_version:version,action:panel,reason:reason.trim()});
        show('');refresh();
      })}>
      <p>{t(panel==='return'?'wiki.returnNote':'wiki.withdrawNote')}</p>
      <Input.TextArea rows={4} maxLength={1000} placeholder={t('wiki.reason')} value={reason} onChange={e=>setReason(e.target.value)}/>
      {action.error&&<Alert type="error" title={action.error}/>}
    </Modal>
    <Modal open={panel==='publish'} title={t('发布')+' · v'+version} confirmLoading={action.busy}
      okText={t('发布')} onCancel={()=>show('')} onOk={()=>void action.run(async()=>{
        await post(base+'/publish',{generation,expected_version:version});show('');refresh();
      })}>{t('wiki.review')}{action.error&&<Alert type="error" title={action.error}/>}</Modal>
    <Drawer open={!!source||panel==='history'} title={panel==='history'?t('版本历史'):t('wiki.refs')} onClose={()=>show('')} size="large">
      {source ? <><small>{source.chunk_id}</small><p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{source.content}</p></> :
        <>{versions.data?.map(v=><Button key={v.version} type={v.version===version?'primary':'text'}
          onClick={()=>choose(v.version)}>v{v.version} · {new Date(v.created_at).toLocaleString()}</Button>)}
          {(versions.error||previous.error)&&<Alert type="error" title={versions.error||previous.error}/>}
          {previous.data?.version===version&&<><h2>{previous.data.title}</h2><Decisions page={previous.data}/><Body page={previous.data}/></>}
        </>}
    </Drawer>
  </>;
}
