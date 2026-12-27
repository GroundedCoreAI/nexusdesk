import { WikiHealth } from './WikiHealth';
import { WikiSynthesis } from './WikiSynthesis';
import { useEffect, useState } from 'react';
import { Alert, Button, Checkbox, Drawer, Empty, Input, Modal, Progress, Spin, Tag } from 'antd';
import { BookOutlined, FileTextOutlined, HistoryOutlined, ReloadOutlined, SearchOutlined, SettingOutlined } from '@ant-design/icons';
import { t } from '../../../i18n';
import { post, put } from '../../../shared/api/client';
import { useAccess, useAction, useResource } from '../../../shared/components/ui';
import { wikiPath, jobLabel, type WikiRow, type WikiSettings, type Job } from './wikiApi';
import { WikiArticle } from './WikiArticle';
import './wiki.css';

export interface KnowledgeWikiProps { libraryId: string; admin: boolean }
export function KnowledgeWiki({ libraryId, admin }: KnowledgeWikiProps) {
  const root = wikiPath(libraryId);
  const { permissions } = useAccess();
  const manage = admin || permissions.includes('knowledge.manage');
  const publish = admin || permissions.includes('knowledge.publish');
  const config = useResource<WikiSettings>(root, 15000);
  const settings = config.data;
  const enabled = settings?.enabled;
  const jobs = useResource<Job[]>(enabled && manage ? root+'/jobs' : null, 3000);
  const latest = jobs.data?.[0];
  const working = latest && ['queued','running'].includes(latest.status);
  const list = useResource<WikiRow[]>(enabled ? root+(manage?'/drafts':'/pages') : null, 30000);
  const [active, select] = useState('');
  const [query, search] = useState('');
  const [panel, show] = useState('');
  const [auto, setAuto] = useState(true);
  const [revision, bump] = useState(0);
  const action = useAction();
  const lastCompleted = jobs.data?.find(job=>job.status==='completed')?.id;
  const refresh = () => { list.refresh(); bump(n=>n+1); };
  useEffect(()=>{ if (lastCompleted) list.refresh(); }, [lastCompleted,list.refresh]);
  const rows = list.error ? [] : list.data ?? [];
  const filtered = rows.filter(p=>p.title.toLowerCase().includes(query.trim().toLowerCase()));
  const current = rows.find(p=>p.id===active) ?? rows[0];
  function configure(next:boolean) {
    if (!settings) return;
    void action.run(async()=>{
      await put(root,{generation:settings.generation,enabled:next,auto_update:auto});
      show(''); config.refresh(); search('');
    });
  }
  function schedule(mode:Job['mode']) {
    void action.run(async()=>{
      await post(root+'/jobs',{mode,generation:settings?.generation});
      jobs.refresh(); show('');
    });
  }
  const error = config.error || (enabled && (jobs.error || list.error)) || action.error;
  return <div className="wk">
    {error && <Alert type="error" showIcon title={error} action={<Button onClick={()=>{action.clear();config.refresh();}}>{t('刷新')}</Button>}/>}
    {config.error ? null : !settings ? <Spin className="wk-loader"/> : !enabled ?
      <div className="wk-welcome">
        <BookOutlined className="wk-book"/><h2>{t('wiki.enable')}</h2><p>{t('wiki.intro')}</p>
        <Button type="primary" size="large" disabled={!manage} onClick={()=>{setAuto(true);show('enable');}}>
          {t(manage?'wiki.enable':'wiki.admin')}</Button>
        <small>{t('wiki.liveNote')}</small>
      </div> : <>
      <header><BookOutlined/><b>{t('wiki.name')}</b>
        <Tag color="blue">{t('wiki.count {{count}}',{count:rows.length})}</Tag>
        <span style={{flex:1}}/>
        {manage && <>
          <WikiHealth root={root} select={id=>{search('');select(id);refresh();}}/>
          {(admin || (permissions.includes('model.invoke') && permissions.includes('model.read'))) &&
            <WikiSynthesis root={root} rows={rows} generation={settings.generation}
              done={id=>{search('');select(id);refresh();}}/>}
          <Button type="text" icon={<HistoryOutlined/>} onClick={()=>show('jobs')}>{t('wiki.history')}</Button>
          <Button disabled={!!working||action.busy} icon={<ReloadOutlined/>} onClick={()=>schedule('incremental')}>{t('wiki.update')}</Button>
          <Button aria-label={t('wiki.settings')} icon={<SettingOutlined/>} onClick={()=>{setAuto(settings.auto_update);show('settings');}}/>
        </>}
      </header>
      {manage && latest && <div className="wk-status">
        <Tag color={latest.status==='failed'?'red':working?'blue':'default'}>{jobLabel(latest)}</Tag>
        {working ? <><span>{latest.processed} / {latest.total}</span>
          <Progress style={{width:160}} showInfo={false} percent={latest.total?100*latest.processed/latest.total:0}/>
          <Button size="small" disabled={action.busy} onClick={()=>void action.run(async()=>{
            await post(root+'/jobs/'+latest.id+'/cancel'); jobs.refresh();
          })}>{t('取消')}</Button></> : <span>{t('wiki.stats {{drafted}} {{protected}}',latestStats(latest))}</span>}
      </div>}
      {list.loading ? <Spin className="wk-loader"/> : !rows.length ?
        <Empty className="wk-empty" description={t(working?'wiki.building':manage?'wiki.wait':'wiki.unpublished')}/> :
        <div className="wk-grid">
          <nav><Input allowClear prefix={<SearchOutlined/>} value={query} placeholder={t('wiki.search')} onChange={e=>search(e.target.value)}/>
            {[false,true].map(live=>{
              const items=filtered.filter(p=>p.published===live);
              return items.length>0 && <details key={String(live)+query} open>
                <summary>{t(live?'已发布':'草稿')} · {items.length}</summary>
                {items.map(p=><button key={p.id} className={current.id===p.id?'wk-selected':''} onClick={()=>select(p.id)}>
                  <FileTextOutlined/>{p.title}</button>)}
              </details>;
            })}
            {!filtered.length && <p>{t('wiki.none')}</p>}
          </nav>
          <WikiArticle key={current.id+'-'+revision} root={root} row={current} rows={rows} manage={manage}
            publish={publish} generation={settings.generation} refresh={refresh} select={select}/>
        </div>}
    </>}
    <Modal open={panel==='enable'} title={t('wiki.enable')} okText={t('wiki.enable')} confirmLoading={action.busy}
      onCancel={()=>show('')} onOk={()=>configure(true)}>
      <p>{t('wiki.liveNote')}</p><Checkbox checked={auto} onChange={e=>setAuto(e.target.checked)}>{t('wiki.auto')}</Checkbox>
    </Modal>
    <Drawer open={panel==='settings'||panel==='jobs'} onClose={()=>show('')} title={t(panel==='jobs'?'wiki.history':'wiki.settings')}>
      {panel==='settings' ? <div className="wk-options">
        <Checkbox checked={auto} onChange={e=>setAuto(e.target.checked)}>{t('wiki.auto')}</Checkbox>
        <Button type="primary" disabled={working||action.busy||auto===settings?.auto_update} onClick={()=>configure(true)}>{t('保存')}</Button>
        <Button disabled={working||action.busy} onClick={()=>schedule('full')}>{t('wiki.full')}</Button>
        <p>{t('wiki.offNote')}</p>
        <Button danger disabled={action.busy} onClick={()=>{setAuto(!!settings?.auto_update);show('disable');}}>{t('wiki.disable')}</Button>
      </div> : jobs.data?.map(job=><div className="wk-record" key={job.id}>
        <b>{t(job.mode==='full'?'wiki.full':'wiki.update')} · {jobLabel(job)}</b>
        <p>{new Date(job.created_at).toLocaleString()}</p>
        <small>{job.processed}/{job.total} · {t('wiki.stats {{drafted}} {{protected}}',latestStats(job))}</small>
      </div>)}
    </Drawer>
    <Modal open={panel==='disable'} title={t('wiki.disable')} onCancel={()=>show('')} confirmLoading={action.busy}
      okButtonProps={{danger:true}} onOk={()=>configure(false)}>{t('wiki.offNote')}</Modal>
  </div>;
}
function latestStats(job:Job) {return {drafted:job.drafted,protected:job.protected};}
