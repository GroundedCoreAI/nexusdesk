import { SearchField } from '../../shared/components/SearchField';
import {consoleTheme} from '../../styles/theme';
import { useEffect, useState } from 'react';
import { Alert, App, Button, Card, Checkbox, ConfigProvider, Dropdown, Empty, Form, Input, InputNumber, Modal, Pagination, Select, Space, Skeleton, Spin, Switch, Table, Tabs, Tag, Typography } from 'antd';
import { ApiOutlined, ArrowLeftOutlined, ArrowRightOutlined, DeleteOutlined, MoreOutlined, PlusOutlined, ReloadOutlined, UndoOutlined } from '@ant-design/icons';
import { t, dateTime } from '../../i18n';
import { api, patch, post, put } from '../../shared/api/client';
import { useAccess, useResource } from '../../shared/components/ui';
import { IntegrationDocs, Debugger } from './Integration';
import {Integrations,WebhookPanel,appBody} from './Enterprise';
import './open-platform.css';
import {IdentityPage,EmbedSettings} from './Identity';
import { ChannelsPage } from '../channels/ChannelsPage';

export const ROOT='/open-platform/applications';
export interface AppTarget { target_kind:'agent'|'service_application'; target_id:string; version_pin:number|null; key?:string|null; name?:string|null; status?:string|null; published_version?:number|null; version?:number|null; pinned?:boolean|null }
export interface Application { id:string;name:string;description:string;enabled:boolean;agent_ids:string[];rpm:number;max_concurrency:number;revision:number;created_at:string;archived?:boolean;agent_versions?:Record<string,number>;knowledge_base_ids?:string[];target?:AppTarget|null }
interface ArchiveImpact { name:string;active_keys:number;embed_enabled:boolean;hosted_enabled:boolean;requests_30d:number;service_applications:number }
interface PurgeImpact { name:string;keys:number;request_logs:number;sessions:number;runs:number;webhooks:number;service_applications:number }
export interface ServiceAppOption { id:string;application_key:string;name:string;status:string;published_version:number;agent_id?:string|null;agent_name?:string|null }
interface Agent { id:string;name:string;published_version:number }
interface Key { id:string;prefix:string;active:boolean;created_at:string;expires_at:string|null;revoked_at:string|null }
interface Log { id:string;route:string;method:string;status:number;duration_ms:number;error_code:string|null;run_id:string|null;run_status:string|null;run_error:string|null;run_duration_ms:number|null;created_at:string }
const errorOf=(e:unknown)=>e instanceof Error?e.message:String(e);

function Editor({value,agents,preset,close,saved}:{value:Application|null;agents:Agent[];preset?:{subject?:string;version?:number};close:()=>void;saved:(app:Application)=>void}) {
  const [form]=Form.useForm();const [busy,setBusy]=useState(false);const [error,setError]=useState('');
  const bound=value&&value.target?.target_kind==='service_application'?value.target:null;
  // Binding a Service Application is optional: once bound, the wrapped agent
  // is associated automatically and the delivery target drives the runtime;
  // otherwise the application falls back to a legacy agent authorization.
  // Coming from a service application's delivery tab the binding is preset and
  // locked: an unbound open-platform application silently runs the bare agent,
  // so letting the user clear it here would produce a page that looks correct
  // but ignores skills, knowledge and rules.
  const [subject,setSubject]=useState<string|undefined>(bound?.target_id||preset?.subject);
  const [pin,setPin]=useState<number|undefined>(bound?.version_pin||preset?.version||undefined);
  const locked=!value&&!!preset?.subject;
  const catalog=useResource<ServiceAppOption[]>('/open-platform/service-applications');
  const versions=useResource<{version:number}[]>(subject?`${ROOT}/service-applications/${subject}/versions`:null);
  const chosen=(catalog.data||[]).find(a=>a.id===subject);
  useEffect(()=>{if(!subject)return;const app=(catalog.data||[]).find(x=>x.id===subject);if(app?.agent_id)form.setFieldValue('agent_ids',[app.agent_id]);},[subject,catalog.data,form]);
  return <Modal open title={value?t('编辑应用'):t('创建应用')} onCancel={close} onOk={()=>form.submit()} confirmLoading={busy} width={640} destroyOnHidden>
    {error&&<Alert type="error" title={error} showIcon/>}<Form form={form} layout="vertical" initialValues={value||{enabled:true,agent_ids:[],rpm:120,max_concurrency:5}} onFinish={async values=>{setBusy(true);setError('');try{
      if(locked&&!subject){setError(t('请选择要绑定的服务应用'));return;}
      const base=value?appBody(value):{enabled:true,agent_ids:[],rpm:120,max_concurrency:5,knowledge_base_ids:[]};
      // ``values`` carries the edited name/description/limits; the subject
      // branch must still merge it in or renames on bound apps are silently
      // ignored (they used to be).
      const payload=subject
        ?{...base,...values,agent_ids:chosen?.agent_id?[chosen.agent_id]:[],agent_versions:{},service_application_id:subject,service_application_version:pin||null}
        :{...base,...values,agent_versions:Object.fromEntries(Object.entries(value?.agent_versions||{}).filter(([id])=>(values.agent_ids||[]).includes(id))),service_application_id:null,service_application_version:null};
      const result=value?await put<Application>(`${ROOT}/${value.id}`,payload):await post<Application>(ROOT,payload);saved(result);}catch(e){const msg=errorOf(e);setError(msg.includes('application_name_taken')?t('应用名称已存在，请换一个名称'):msg);}finally{setBusy(false);}}}>
      {locked&&<Alert showIcon type="info" style={{marginBottom:16}} title={t('从服务应用创建：绑定关系已锁定')} description={t('技能、连接、规则与知识随该服务应用的发布版本生效；如需改为仅授权 Agent，请在开放平台单独创建。')}/>}
      <Form.Item name="name" label={t('应用名称')} rules={[{required:true,whitespace:true}]}><Input maxLength={100} showCount/></Form.Item>
      <Form.Item name="description" label={t('描述')}><Input.TextArea rows={3} maxLength={1000}/></Form.Item>
      <Form.Item label={t('绑定服务应用')} required={locked} extra={t('绑定后，会话由该服务应用承接，技能、连接与知识随其发布版本生效。')}>
        <Select allowClear={!locked} showSearch optionFilterProp="label" placeholder={t('选择已发布的服务应用')} value={subject} loading={catalog.loading} disabled={busy||locked} onChange={v=>{setSubject(v);setPin(undefined);const app=(catalog.data||[]).find(x=>x.id===v);if(app?.agent_id)form.setFieldValue('agent_ids',[app.agent_id]);}} options={(catalog.data||[]).map(a=>({value:a.id,label:`${a.name} · v${a.published_version}`}))}/>
      </Form.Item>
      <Form.Item label={t('服务应用版本')} extra={t('固定版本后，新会话使用指定版本；留空跟随最新发布版本。')}>
        <Select allowClear placeholder={t('跟随当前发布版本')} value={pin} loading={versions.loading} disabled={busy||!subject} onChange={v=>setPin(v||undefined)} options={[...(versions.data||[]).map(v=>({value:v.version,label:`v${v.version}`}))]}/>
      </Form.Item>
      {!subject&&!locked&&<Alert showIcon type="warning" style={{marginBottom:16}} title={t('未绑定服务应用：仅授权基础 Agent')} description={t('客服场景下技能、业务规则、知识库与人工转接都不会生效；如需这些能力，请先绑定服务应用。')}/>}
      {!subject&&<Form.Item name="agent_ids" label={t('授权 Agent')} extra={t('仅可授权已发布的 Agent，可在集成配置中固定版本。')}><Select mode="multiple" showSearch optionFilterProp="label" disabled={busy} options={agents.map(a=>({value:a.id,label:`${a.name} · v${a.published_version}`}))}/></Form.Item>}
      <div className="op-form-row"><Form.Item name="rpm" label={t('每分钟请求上限')} rules={[{required:true}]}><InputNumber min={1} max={10000} precision={0}/></Form.Item><Form.Item name="max_concurrency" label={t('最大并发运行数')} rules={[{required:true}]}><InputNumber min={1} max={100} precision={0}/></Form.Item><Form.Item name="enabled" label={t('启用应用')} valuePropName="checked"><Switch/></Form.Item></div>
    </Form></Modal>;
}

interface AppChannelRow { id:string;name:string;provider:string;enabled:boolean;application_id:string;application_version:number;credentials_configured:boolean;last_activity_at?:string|null }

function AppChannels({app,onNavigate}:{app:Application;onNavigate:(path:string)=>void}) {
  const {admin}=useAccess();const {message}=App.useApp();
  const rows=useResource<AppChannelRow[]>('/channels');
  const bound=app.target?.target_kind==='service_application';
  const list=(rows.data||[]).filter(ch=>bound&&ch.application_id===app.target?.target_id);
  return <Card title={t('客服渠道')}>
    {bound?<Alert showIcon type="info" title={t('渠道由本应用绑定的服务应用承接，钉定其发布版本。')} description={t('跨应用管理、创建渠道与轮换令牌请前往客服渠道总览。')}/>
      :<Alert showIcon type="info" title={t('渠道按服务应用绑定；本应用未绑定服务应用，请先在编辑应用中选择绑定的服务应用。')}/>}
    <Table<AppChannelRow> rowKey="id" dataSource={list} loading={rows.loading} pagination={false} scroll={{x:760}} locale={{emptyText:<Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t('该服务应用暂无渠道')}/>}} columns={[
      {title:t('渠道'),render:(_,ch)=><div><strong>{ch.name}</strong><br/><Typography.Text type="secondary" style={{fontSize:12}}>{ch.provider}</Typography.Text></div>,width:200},
      {title:t('状态'),render:(_,ch)=><Space size={4} wrap><Tag color={ch.enabled?'success':'default'}>{ch.enabled?t('已启用'):t('已停用')}</Tag><Tag color={ch.credentials_configured?'success':'gold'}>{ch.credentials_configured?t('凭据已配置'):t('凭据未配置')}</Tag></Space>,width:180},
      {title:t('应用版本'),render:(_,ch)=><Tag color="blue">v{ch.application_version}</Tag>,width:100},
      {title:t('最近活动'),dataIndex:'last_activity_at',render:v=>v?dateTime(v):'—',width:180},
      {title:t('操作'),render:(_,ch)=><Button type="link" size="small" disabled={!admin} onClick={async()=>{try{await patch(`/channels/${ch.id}`,{enabled:!ch.enabled});rows.refresh();}catch(e){message.error(errorOf(e));}}}>{ch.enabled?t('停用'):t('启用')}</Button>,width:100},
    ]}/>
    <Space style={{marginTop:16}}><Button type="link" onClick={()=>onNavigate(bound?`/open-platform/channels?application_id=${app.target?.target_id}`:'/open-platform/channels')}>{t('前往客服渠道总览')} →</Button></Space>
  </Card>;
}

function Keys({app}:{app:Application}) {
  const {admin}=useAccess();const {modal}=App.useApp();const keys=useResource<Key[]>(`${ROOT}/${app.id}/keys`);
  const [issue,setIssue]=useState<{replace?:string}|null>(null);const [days,setDays]=useState<number|null>(90);const [grace,setGrace]=useState<number|null>(60);const [secret,setSecret]=useState('');const [busy,setBusy]=useState(false);const [error,setError]=useState('');
  return <Card title={t('应用密钥')} extra={<Button type="primary" disabled={!admin} icon={<PlusOutlined/>} onClick={()=>{setError('');setIssue({});}}>{t('创建密钥')}</Button>}>
    <Alert showIcon type="info" title={t('密钥仅在创建时展示一次，请妥善保存。')} description={t('密钥只授权当前应用，不具备后台管理权限。轮换时可设置旧密钥的过渡有效期。')}/>
    {(error||keys.error)&&<Alert type="error" title={error||keys.error}/>}
    <Table<Key> rowKey="id" dataSource={keys.data||[]} loading={keys.loading} pagination={{pageSize:10}} scroll={{x:760}} columns={[
      {title:t('密钥'),dataIndex:'prefix',render:v=><code>{v}</code>},{title:t('状态'),render:(_,k)=><Tag color={k.active?'success':'default'}>{k.active?t('有效'):k.revoked_at?t('已撤销'):t('已过期')}</Tag>},
      {title:t('创建时间'),dataIndex:'created_at',render:dateTime},{title:t('过期时间'),dataIndex:'expires_at',render:v=>v?dateTime(v):t('永不过期')},
      {title:t('操作'),render:(_,k)=><Space><Button type="link" disabled={!admin||!k.active} onClick={()=>{setError('');setIssue({replace:k.id});}}>{t('轮换')}</Button><Button danger type="link" disabled={!admin||!k.active} onClick={()=>modal.confirm({title:t('撤销此密钥？'),content:t('使用此密钥的后续请求将被拒绝。'),onOk:async()=>{await post(`${ROOT}/${app.id}/keys/${k.id}/revoke`);keys.refresh();}})}>{t('撤销')}</Button></Space>}
    ]}/>
    <Modal open={!!issue} title={issue?.replace?t('轮换密钥'):t('创建密钥')} onCancel={()=>setIssue(null)} confirmLoading={busy} onOk={async()=>{setBusy(true);setError('');try{const result=await post<{key:string}>(`${ROOT}/${app.id}/keys`,{expires_at:days?new Date(Date.now()+days*86400000).toISOString():null,replace_id:issue?.replace||null,grace_minutes:issue?.replace?grace||0:0});setSecret(result.key);setIssue(null);keys.refresh();}catch(e){setError(errorOf(e));}finally{setBusy(false);}}}>
      {error&&<Alert type="error" title={error}/>}<Form layout="vertical"><Form.Item label={t('有效天数（留空为永不过期）')}><InputNumber value={days} onChange={setDays} min={1} max={3650} precision={0}/></Form.Item>{issue?.replace&&<Form.Item label={t('旧密钥过渡期（分钟）')}><InputNumber value={grace} onChange={setGrace} min={0} max={1440} precision={0}/></Form.Item>}</Form>
    </Modal>
    <Modal destroyOnHidden maskClosable={false} open={!!secret} title={t('请保存新密钥')} onCancel={()=>modal.confirm({title:t('确认已保存密钥？'),content:t('关闭后无法再次查看完整密钥；若丢失，可通过轮换生成新密钥（旧密钥可设过渡期）。'),okText:t('已保存，关闭'),cancelText:t('返回查看'),onOk:()=>setSecret('')})} footer={<Button type="primary" onClick={()=>setSecret('')}>{t('我已保存')}</Button>}>
      <Alert showIcon type="warning" title={t('关闭后无法再次查看完整密钥。')}/><Typography.Paragraph className="op-secret" code copyable={{text:secret,tooltips:[t('复制密钥'),t('已复制')]}}>{secret}</Typography.Paragraph>
    </Modal>
  </Card>;
}

function Logs({app}:{app:Application}) {
  const [page,setPage]=useState(1);const [errors,setErrors]=useState(false);const [search,setSearch]=useState('');const [id,setId]=useState('');
  const rows=useResource<{items:Log[];total:number}>(`${ROOT}/${app.id}/logs?page=${page}&errors_only=${errors}${id?'&request_id='+encodeURIComponent(id):''}`);
  return <Card title={t('调用日志')} extra={<Button icon={<ReloadOutlined/>} onClick={rows.refresh}>{t('刷新')}</Button>}>
    <div className="op-toolbar workspace-controls ui-filterbar"><SearchField value={search} onChange={e=>setSearch(e.target.value)} placeholder="Request ID" onSearch={()=>{setPage(1);setId(search.trim());}} allowClear/><Checkbox checked={errors} onChange={e=>{setErrors(e.target.checked);setPage(1);}}>{t('只看失败请求')}</Checkbox></div>
    <p className="op-muted">{t('响应耗时统计到响应头生成；SSE 的完整执行耗时请查看运行耗时。日志不记录密钥和请求正文。')}</p>
    {rows.error&&<Alert type="error" title={rows.error}/>}<Table<Log> rowKey="id" dataSource={rows.data?.items||[]} loading={rows.loading} pagination={false} scroll={{x:1200}} expandable={{expandedRowRender:r=><div className="op-log-detail"><Typography.Text copyable>Request ID: {r.id}</Typography.Text><Typography.Text copyable={!!r.run_id}>Run ID: {r.run_id||'—'}</Typography.Text><span>{r.error_code||r.run_error||'—'}</span></div>}} columns={[
      {title:t('时间'),dataIndex:'created_at',render:dateTime,width:180},{title:t('接口'),render:(_,r)=><code>{r.method} {r.route}</code>},
      {title:'HTTP',dataIndex:'status',render:v=><Tag color={v>=400?'error':'success'}>{v}</Tag>,width:80},{title:t('响应耗时'),dataIndex:'duration_ms',render:v=>`${v} ms`,width:110},{title:t('运行状态'),dataIndex:'run_status',render:v=>v||'—',width:110},{title:t('运行耗时'),dataIndex:'run_duration_ms',render:v=>v==null?'—':`${Math.round(v)} ms`,width:110}
    ]}/><Pagination current={page} pageSize={20} total={rows.data?.total||0} onChange={setPage} showSizeChanger={false}/>
  </Card>;
}

function ApplicationWorkspace({route,onNavigate}:{route:string;onNavigate:(path:string)=>void}) {
  const {admin}=useAccess();const {message}=App.useApp();
  // ``route`` carries the hash path plus its query string, so split once here:
  // the delivery tab deep-links into "create an application bound to this
  // service application and version", and the id must not swallow the query.
  const [base,query]=route.split('?');
  const params=new URLSearchParams(query||'');
  const appId=base.split('/')[2]||'';const tab=base.split('/')[3]||'settings';
  const presetSubject=params.get('service_application_id')||'';
  const presetVersion=Number(params.get('application_version')||'')||undefined;
  const [page,setPage]=useState(1);const [status,setStatus]=useState('all');const [draft,setDraft]=useState('');const [q,setQ]=useState('');const [editing,setEditing]=useState<{value:Application|null;preset?:{subject?:string;version?:number}}|null>(null);
  const [deleting,setDeleting]=useState<{app:Application;impact:ArchiveImpact|null;confirm:string}|null>(null);const [archiving,setArchiving]=useState(false);const [purging,setPurging]=useState<{app:Application;impact:PurgeImpact|null;confirm:string}|null>(null);
  useEffect(()=>{
    if(params.get('create')!=='1'||appId||!admin)return;
    setEditing(current=>current??{value:null,preset:presetSubject?{subject:presetSubject,version:presetVersion}:undefined});
  },[admin,appId,presetSubject,presetVersion,query]);
  const catalog=useResource<{items:Application[];total:number}>(!appId?`${ROOT}?page=${page}&q=${encodeURIComponent(q)}${status==='archived'?'&archived=true':status!=='all'?'&enabled='+(status==='enabled'):"&archived=false"}`:null);
  const detail=useResource<Application>(appId?`${ROOT}/${appId}`:null);const agents=useResource<Agent[]>('/open-platform/agents');
  const app=detail.data;const error=catalog.error||detail.error||agents.error;
  const openDelete=(a:Application)=>{setDeleting({app:a,impact:null,confirm:''});api<ArchiveImpact>(`${ROOT}/${a.id}`,{method:'DELETE'}).then(impact=>setDeleting(s=>s&&s.app.id===a.id?{...s,impact}:s)).catch(e=>{setDeleting(null);message.error(errorOf(e));});};
  const confirmDelete=async()=>{if(!deleting)return;setArchiving(true);try{await api<void>(`${ROOT}/${deleting.app.id}?confirm=true`,{method:'DELETE'});setDeleting(null);catalog.refresh();message.success(t('应用已删除'));}catch(e){message.error(errorOf(e));}finally{setArchiving(false);}};
  const restoreApp=async(a:Application)=>{try{await post(`${ROOT}/${a.id}/restore`);catalog.refresh();message.success(t('应用已恢复'));}catch(e){message.error(errorOf(e));}};
  const openPurge=(a:Application)=>{setPurging({app:a,impact:null,confirm:''});api<PurgeImpact>(`${ROOT}/${a.id}?purge=true`,{method:'DELETE'}).then(impact=>setPurging(s=>s&&s.app.id===a.id?{...s,impact}:s)).catch(e=>{setPurging(null);message.error(errorOf(e));});};
  const confirmPurge=async()=>{if(!purging)return;setArchiving(true);try{await api<void>(`${ROOT}/${purging.app.id}?confirm=true&purge=true`,{method:'DELETE'});setPurging(null);catalog.refresh();message.success(t('应用已彻底删除'));}catch(e){message.error(errorOf(e));}finally{setArchiving(false);}};
  return <ConfigProvider theme={consoleTheme}><div className="op-workspace">
    {error&&<Alert type="error" showIcon title={error} action={<Button onClick={()=>{catalog.refresh();detail.refresh();agents.refresh();}}>{t('重试')}</Button>}/>}
    {!appId?<section className="op-catalog">
      <header>
        <div>
          <h3>{t('企业应用')} {!catalog.loading && catalog.data && <small>{t('共 {{count}} 个应用',{count:catalog.data.total})}</small>}</h3>
          <p>{t('将 Agent 接入企业业务系统，独立管理授权、密钥与调用记录。')}</p>
        </div>
        <Button aria-label={t('创建应用')} type="primary" icon={<PlusOutlined aria-hidden/>} disabled={!admin} onClick={()=>setEditing({value:null})}>{t('创建应用')}</Button>
      </header>
      <div className="op-filters">
        <Space wrap size={4} role="group" aria-label={t('状态')}>
          {[{value:'all',label:t('全部')},{value:'enabled',label:t('已启用')},{value:'disabled',label:t('已停用')},{value:'archived',label:t('已归档')}].map(item=>
            <Button key={item.value} type="text" aria-pressed={status===item.value} onClick={()=>{setStatus(item.value);setPage(1);}}>{item.label}</Button>
          )}
        </Space>
        <SearchField placeholder={t('搜索应用名称')} value={draft} onChange={e=>setDraft(e.target.value)} onSearch={v=>{setQ(v.trim());setPage(1);}}/>
      </div>
      {catalog.loading ? <div className="op-grid">
        {[0,1,2].map(key=><Card key={key}><Skeleton active avatar paragraph={{rows:2}}/></Card>)}
      </div> : catalog.data?.items.length ? <div className="op-grid">
        {catalog.data.items.map(a=><Card key={a.id} className="op-app-card">
          <div className="op-card-top">
            <div className="op-icon"><ApiOutlined/></div>
            <div className="op-app-name">
              <h3 title={a.name}>{a.name}</h3>
              <span className="op-status" data-state={a.archived?'archived':a.enabled?'enabled':'disabled'}>
                {a.archived?t('已归档'):a.enabled?t('已启用'):t('已停用')}
              </span>
            </div>
            {admin && <Dropdown trigger={['click']} menu={{items:[a.archived
              ? {key:'purge',danger:true,icon:<DeleteOutlined/>,label:t('彻底删除'),onClick:()=>openPurge(a)}
              : {key:'delete',danger:true,icon:<DeleteOutlined/>,label:t('删除应用'),onClick:()=>openDelete(a)}
            ]}}>
              <Button type="text" size="small" aria-label={t('更多操作')} icon={<MoreOutlined/>}/>
            </Dropdown>}
          </div>
          <p className="op-description" title={a.description||undefined}>{a.description||t('暂无描述')}</p>
          <div className="op-card-footer">
            <span>{a.target?.target_kind==='service_application'?t('交付：{{name}}',{name:a.target.name||a.target.key||''}):t('授权 {{count}} 个 Agent',{count:a.agent_ids.length})}</span>
            {a.archived
              ? admin && <Button type="link" icon={<UndoOutlined/>} onClick={()=>void restoreApp(a)}>{t('恢复')}</Button>
              : <Button className="op-manage" type="link" icon={<ArrowRightOutlined aria-hidden/>} iconPlacement="end" onClick={()=>onNavigate(`/open-platform/${a.id}/settings`)}>{t('管理')}</Button>}
          </div>
        </Card>)}
      </div> : !catalog.error && <Empty description={q||status!=='all' ? status==='archived'&&!q?t('没有已归档的应用'):t('暂无匹配记录') : t('创建第一个应用，开始企业集成。')}>
        {q||status!=='all'
          ? <Button onClick={()=>{setDraft('');setQ('');setStatus('all');setPage(1);}}>{t('重置')}</Button>
          : admin && <Button type="primary" onClick={()=>setEditing({value:null})}>{t('创建应用')}</Button>}
      </Empty>}
      <Pagination hideOnSinglePage current={page} pageSize={20} total={catalog.data?.total||0} onChange={setPage} showSizeChanger={false}/>
    </section>:detail.loading?<Spin/>:app?<>
      <div className="op-heading"><Space><Button icon={<ArrowLeftOutlined/>} aria-label={t('返回应用列表')} onClick={()=>onNavigate('/open-platform')}/><div><h2>{app.name}</h2><Typography.Text type="secondary" copyable>App ID: {app.id}</Typography.Text></div></Space><Tag color={app.enabled?'success':'default'}>{app.enabled?t('已启用'):t('已停用')}</Tag></div>
      <Tabs destroyOnHidden activeKey={tab} onChange={key=>onNavigate(`/open-platform/${app.id}/${key}`)} items={[{key:'settings',label:t('应用配置')},{key:'integrations',label:t('集成配置')},{key:'channels',label:t('客服渠道')},{key:'embed',label:t('聊天页面')},{key:'webhook',label:t('Webhook 回调')},{key:'keys',label:t('应用密钥')},{key:'docs',label:t('接入文档')},{key:'debug',label:t('在线调试')},{key:'logs',label:t('调用日志')}]} />
      {tab==='settings'&&<Card title={t('应用配置')} extra={<Button disabled={!admin} onClick={()=>setEditing({value:app})}>{t('编辑应用')}</Button>}><p>{app.description||t('暂无描述')}</p>
        {app.target?.target_kind==='service_application'?<>
          <div className="op-stats"><div><strong>v{app.target.version??'—'}</strong><span>{t('交付版本')}</span></div><div><strong>{app.rpm}</strong><span>{t('每分钟请求上限')}</span></div><div><strong>{app.max_concurrency}</strong><span>{t('最大并发运行数')}</span></div></div>
          <Space wrap><Tag color="processing">{t('服务应用')}：{app.target.name||app.target.key||app.target.target_id}</Tag>{app.target.pinned?<Tag color="purple">{t('钉定 v{{version}}',{version:app.target.version})}</Tag>:<Tag>{t('跟随最新发布版本')}</Tag>}{app.target.status&&<Tag>{app.target.status}</Tag>}</Space>
          <p className="op-muted">{t('会话由该服务应用承接，走同一套客户会话链路：技能、连接、规则与知识随发布版本生效。')}</p>
        </>:<>
          <div className="op-stats"><div><strong>{app.agent_ids.length}</strong><span>{t('授权 Agent')}</span></div><div><strong>{app.rpm}</strong><span>{t('每分钟请求上限')}</span></div><div><strong>{app.max_concurrency}</strong><span>{t('最大并发运行数')}</span></div></div>
          <Space wrap>{app.agent_ids.map(id=><Tag key={id}>{agents.data?.find(a=>a.id===id)?.name||id}</Tag>)}</Space>
          <p className="op-muted">{t('仅可授权已发布的 Agent，可在集成配置中固定版本。')}</p>
        </>}
      </Card>}
      {tab==='embed'&&<EmbedSettings app={app}/>}{tab==='integrations'&&<Integrations key={`${app.id}:${app.revision}`} app={app} agents={agents.data||[]} saved={detail.refresh}/>}{tab==='channels'&&<AppChannels key={app.id} app={app} onNavigate={onNavigate}/>}{tab==='webhook'&&<WebhookPanel key={app.id} app={app}/>}{tab==='keys'&&<Keys key={app.id} app={app}/>}{tab==='docs'&&<IntegrationDocs app={app}/ >}{tab==='debug'&&<Debugger key={app.id} app={app} agents={agents.data||[]}/ >}{tab==='logs'&&<Logs key={app.id} app={app}/>}
    </>:null}
    {editing&&<Editor value={editing.value} preset={editing.preset} agents={agents.data||[]} close={()=>setEditing(null)} saved={a=>{setEditing(null);catalog.refresh();detail.refresh();onNavigate(`/open-platform/${a.id}/settings`);}}/>}
    {deleting&&(()=>{const impact=deleting.impact;const needName=!!impact&&(impact.active_keys>0||impact.hosted_enabled);const ok=!!impact&&(!needName||deleting.confirm===deleting.app.name);return <Modal open width={480} title={t('删除应用')} okText={t('删除')} okButtonProps={{danger:true,disabled:!ok}} confirmLoading={archiving} onCancel={()=>setDeleting(null)} onOk={()=>void confirmDelete()}>
      <Alert showIcon type="warning" title={t('删除后应用立即停止对外服务')} description={t('API 密钥立即吊销；iframe 嵌入、公开链接与 Webhook 将返回 404。配置会保留，可在“已归档”列表恢复。')}/>
      <div className="op-impact-name"><span>{t('应用名称')}</span><Typography.Text copyable>{deleting.app.name}</Typography.Text></div>
      <ul className="op-impact">
        <li>{impact?t('有效密钥：{{count}} 个（将被吊销）',{count:impact.active_keys}):t('加载中')}</li>
        <li>{impact?(impact.hosted_enabled?t('公开链接：已开通（将停止访问）'):t('公开链接：未开通')):t('加载中')}</li>
        <li>{impact?(impact.embed_enabled?t('iframe 嵌入：已开通（将停止访问）'):t('iframe 嵌入：未开通')):t('加载中')}</li>
        <li>{impact?t('近 30 天请求：{{count}} 次',{count:impact.requests_30d}):t('加载中')}</li>
        <li>{impact?t('绑定服务应用：{{count}} 个',{count:impact.service_applications}):t('加载中')}</li>
      </ul>
      {needName&&<Form layout="vertical"><Form.Item label={t('输入应用名以确认删除')} required><Input value={deleting.confirm} onChange={e=>setDeleting({...deleting,confirm:e.target.value})} placeholder={deleting.app.name}/></Form.Item></Form>}
      {impact&&<p className="op-muted">{t('归档后可随时恢复；恢复不会重新启用已吊销的密钥。')}</p>}
    </Modal>;})()}
    {purging&&(()=>{const impact=purging.impact;const ok=!!impact&&purging.confirm===purging.app.name;return <Modal open width={480} title={t('彻底删除')} okText={t('彻底删除')} okButtonProps={{danger:true,disabled:!ok}} confirmLoading={archiving} onCancel={()=>setPurging(null)} onOk={()=>void confirmPurge()}>
      <Alert showIcon type="error" title={t('此操作不可恢复')} description={t('将永久删除该应用及其全部数据：密钥、会话、运行记录、请求日志、Webhook 与嵌入配置将一并删除，且无法恢复。')}/>
      <div className="op-impact-name"><span>{t('应用名称')}</span><Typography.Text copyable>{purging.app.name}</Typography.Text></div>
      <ul className="op-impact">
        <li>{impact?t('API 密钥：{{count}} 条记录',{count:impact.keys}):t('加载中')}</li>
        <li>{impact?t('请求日志：{{count}} 条记录',{count:impact.request_logs}):t('加载中')}</li>
        <li>{impact?t('会话：{{count}} 个，运行：{{count2}} 次',{count:impact.sessions,count2:impact.runs}):t('加载中')}</li>
        <li>{impact?t('Webhook：{{count}} 个（将一并删除）',{count:impact.webhooks}):t('加载中')}</li>
        <li>{impact?t('绑定服务应用：{{count}} 个（绑定关系将解除）',{count:impact.service_applications}):t('加载中')}</li>
      </ul>
      <Form layout="vertical"><Form.Item label={t('输入应用名以确认彻底删除')} required><Input value={purging.confirm} onChange={e=>setPurging({...purging,confirm:e.target.value})} placeholder={purging.app.name}/></Form.Item></Form>
    </Modal>;})()}
  </div></ConfigProvider>;
}

export function OpenPlatformPage(props:{route:string;onNavigate:(path:string)=>void}) {
  const [base,query]=props.route.split('?');
  const identity = base === '/open-platform/identity';
  const channels = base === '/open-platform/channels';
  const channelApp=new URLSearchParams(query||'').get('application_id')||'';
  return <div className="op-workspace">
    <Tabs aria-label={t('开放平台接入方式')} activeKey={identity ? 'identity' : channels ? 'channels' : 'applications'} onChange={key=>props.onNavigate(key === 'identity' ? '/open-platform/identity' : key === 'channels' ? '/open-platform/channels' : '/open-platform')} items={[
      {key:'applications',label:t('应用接入')},
      {key:'identity',label:t('企业身份与 SSO')},
      {key:'channels',label:t('客服渠道')},
    ]}/>
    {identity ? <IdentityPage back={()=>props.onNavigate('/open-platform')}/> : channels ? <>
      <div className="op-heading"><div><h2>{t('客服渠道')}</h2><p>{t('接收客服消息，映射客户会话，并拉取 Agent 与人工回复。')}</p></div></div>
      <Alert showIcon type="info" title={t('如何选择接入方式')} description={t('自研网站、App 和企业系统调用 Agent，请用“应用接入”；需要直接对外分享客服页面时，用“独立网页”。接入企业微信、微信客服、飞书、钉钉、Slack、Telegram、Discord 或自建系统消息时，使用“客服渠道”。')}/>
      <ChannelsPage applicationFilter={channelApp}/>
    </> : <ApplicationWorkspace {...props}/>}
  </div>;
}
