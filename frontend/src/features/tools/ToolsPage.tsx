import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import {consoleTheme} from '../../styles/theme';
import { useEffect, useState } from 'react';
import { Alert, App, Button, ConfigProvider, Descriptions, Dropdown, Empty, Input, Modal, Pagination, Select, Space, Spin, Table, Tabs, Tag, Tooltip } from 'antd';
import { ApiOutlined, ArrowLeftOutlined, CopyOutlined, EllipsisOutlined, ExportOutlined, ImportOutlined, PlusOutlined, ReloadOutlined, SearchOutlined, ShoppingOutlined, CustomerServiceOutlined, DatabaseOutlined, SafetyOutlined } from '@ant-design/icons';
import { t, dateTime, errorText } from '../../i18n';
import { api, post, patch } from '../../shared/api/client';
import { Trace, useAccess, useResource } from '../../shared/components/ui';
import { ApiEditor, CollectionEditor } from './WorkspaceForms';
import { ImportDialog, TestDialog } from './WorkspaceOperations';
import { ROOT, type Collection, type Detail, type Page, type ToolApi, type Reference, type Preview, type Version, type Call, type Change } from './workspaceTypes';
import { ConnectorCatalog } from './ConnectorCatalog';
import { ConnectorOverview, connectorCredential } from './ConnectorOverview';
import './workspace.css';

const icons: Record<string,React.ReactNode>={api:<ApiOutlined/>,orders:<ShoppingOutlined/>,support:<CustomerServiceOutlined/>,inventory:<DatabaseOutlined/>,policy:<SafetyOutlined/>};
const textValue=(value:unknown)=>value==null?'—':typeof value==='object'?JSON.stringify(value,null,2):String(value);
function Diff({changes}:{changes:Change[]}) {return changes.length?<Table size="small" pagination={false} rowKey="field" dataSource={changes} scroll={{x:560}} columns={[{title:t('字段'),dataIndex:'field',width:140},{title:t('发布前'),dataIndex:'before',render:v=><pre className="tw-diff-value">{textValue(v)}</pre>},{title:t('发布后'),dataIndex:'after',render:v=><pre className="tw-diff-value">{textValue(v)}</pre>}]}/>:<Empty description={t('没有配置差异')}/>}
function statusLabel(value:string){return ({unpublished:t('未发布'),published:t('已发布'),changed:t('有未发布修改'),succeeded:t('成功'),failed:t('失败'),cancelled:t('已取消'),requires_confirmation:t('待确认')} as Record<string,string>)[value]||value}

export function ToolsPage({route='/tools',onNavigate}:{route?:string;onNavigate?:(path:string)=>void}) {
  const {admin}=useAccess();const {modal,message}=App.useApp();
  const groupId=route.split('/')[2]||'';const tab=route.split('/')[3]||'apis';
  const [catalogRevision,setCatalogRevision]=useState(0);const [query,setQuery]=useState('');const [search,setSearch]=useState('');const [page,setPage]=useState(1);const [includeArchived,setIncludeArchived]=useState(false);
  const [editingGroup,setEditingGroup]=useState<{value:Collection|null;copy?:boolean}|null>(null);const [editingApi,setEditingApi]=useState<{value:ToolApi|null}|null>(null);const [importing,setImporting]=useState(false);const [testing,setTesting]=useState<ToolApi|null>(null);const [error,setError]=useState('');const [busy,setBusy]=useState(false);const [refs,setRefs]=useState<Reference[]|null>(null);const [refView,setRefView]=useState('current');const [preview,setPreview]=useState<{id:string;name:string;data:Preview}|null>(null);const [version,setVersion]=useState<Version|null>(null);const [run,setRun]=useState<string|null>(null);const [callStatus,setCallStatus]=useState('');const [from,setFrom]=useState('');const [to,setTo]=useState('');const [toolFilter,setToolFilter]=useState('');const [versionSearch,setVersionSearch]=useState('');
  const [method, setMethod] = useState<string>();
  const [abilityStatus, setAbilityStatus] = useState<string>();
  const [testPicker, setTestPicker] = useState(false);
  const [testId, setTestId] = useState<string>();
  const [lastTests, setLastTests] = useState<Record<string, string>>({});
  const [filtered, setFiltered] = useState<{ path: string; items: ToolApi[] }>();
  const [filterError, setFilterError] = useState('');
  const stateOf = (ability: ToolApi) => ability.archived ? 'archived' : !ability.enabled ? 'disabled'
    : !ability.published_version ? 'unpublished' : ability.changed ? 'changed' : 'published';
  const filterPath = groupId && tab === 'apis' && (method || abilityStatus)
    ? `${ROOT}/collections/${groupId}?q=${encodeURIComponent(query)}&page_size=100&include_archived=${includeArchived}` : '';
  useEffect(() => {
    if (!filterPath) return;
    const controller = new AbortController();
    setFiltered(undefined);
    setFilterError('');
    async function load() {
      try {
        const items: ToolApi[] = [];
        let index = 1;
        while (true) {
          const result = await api<Detail>(filterPath + '&page=' + index++, { signal: controller.signal });
          items.push(...result.items);
          if (!result.items.length || items.length >= result.total) break;
        }
        if (!controller.signal.aborted) setFiltered({ path: filterPath, items });
      } catch (failure) {
        if (!controller.signal.aborted) setFilterError(errorText(failure instanceof Error ? failure.message : t('加载失败')));
      }
    }
    void load();
    return () => controller.abort();
  }, [filterPath, catalogRevision]);

  const detail=useResource<Detail>(groupId?`${ROOT}/collections/${groupId}?q=${encodeURIComponent(tab==='apis'?query:tab==='versions'?versionSearch:'')}&page=${tab==='apis'&&!filterPath?page:1}&page_size=${tab==='versions'?100:10}&include_archived=${tab==='versions'||includeArchived}`:null);
  const versions=useResource<Page<Version>>(groupId&&tab==='versions'?`${ROOT}/collections/${groupId}/versions?page=${page}${toolFilter?'&tool='+toolFilter:''}`:null);
  const calls=useResource<Page<Call>>(groupId&&tab==='calls'?`${ROOT}/collections/${groupId}/calls?page=${page}&name=${encodeURIComponent(query)}&status=${callStatus}${from?'&since='+encodeURIComponent(new Date(from).toISOString()):''}${to?'&until='+encodeURIComponent(new Date(to).toISOString()):''}`:null);
  const references = useResource<Reference[]>(groupId && tab === 'references' ? `${ROOT}/collections/${groupId}/references` : null);
  const testOptions = useResource<Detail>(groupId && testPicker ? `${ROOT}/collections/${groupId}?page_size=100` : null);
  const testable = (testOptions.data?.items ?? []).filter(ability => ability.enabled && !ability.archived);
  const matching = filtered?.path === filterPath ? filtered.items.filter(ability =>
    (!method || method === (ability.spec.method || 'GET')) && (!abilityStatus || abilityStatus === stateOf(ability))) : [];
  const abilityTotal = filterPath ? matching.length : detail.data?.total ?? 0;
  const abilityPage = Math.max(1, Math.min(page, Math.ceil(abilityTotal / 10)));
  const abilityRows = filterPath ? matching.slice((abilityPage - 1) * 10, abilityPage * 10) : detail.data?.items;
  const [currentCollection, setCurrentCollection] = useState<Collection>();
  useEffect(() => { if (detail.data?.collection.id === groupId) setCurrentCollection(detail.data.collection); }, [detail.data, groupId]);
  const group=detail.data?.collection.id===groupId?detail.data.collection:currentCollection?.id===groupId?currentCollection:undefined;
  function go(path:string){setQuery('');setSearch('');setPage(1);setToolFilter('');setVersionSearch('');setMethod(undefined);setAbilityStatus(undefined);setIncludeArchived(false);setTestPicker(false);if(onNavigate)onNavigate(path);else window.location.hash=path;}
  function refresh(){setCatalogRevision(value=>value+1);detail.refresh();versions.refresh();calls.refresh();references.refresh()}
  async function act(fn:()=>Promise<void>){setError('');setBusy(true);try{await fn()}catch(e){setError(errorText((e as Error).message))}finally{setBusy(false)}}
  const doState=(g:Collection,body:object,a?:ToolApi)=>void act(async()=>{await patch(`${ROOT}/collections/${g.id}${a?'/apis/'+a.id:''}`,{revision:a?.revision||g.revision,...body});refresh();message.success(t('已保存'))});
  function remove(g:Collection,a?:ToolApi){modal.confirm({title:a?t('删除这个 API？'):t('删除这个工具集？'),content:t('仅未发布且无 Agent 引用的内容可以删除；已有发布历史请使用归档。'),okText:t('删除'),okButtonProps:{danger:true},cancelText:t('取消'),onOk:()=>act(async()=>{await api(`${ROOT}/collections/${g.id}${a?'/apis/'+a.id:''}?revision=${a?.revision||g.revision}`,{method:'DELETE'});if(!a&&groupId)go('/tools');refresh()})})}
  async function showRefs(g:Collection,a?:ToolApi){await act(async()=>{setRefView('current');setRefs(await api<Reference[]>(`${ROOT}/collections/${g.id}/references${a?'?tool='+a.id:''}`))})}
  function groupMenu(g:Collection){return {items:[{key:'toggle',label:g.enabled?t('停用'):t('启用'),disabled:!admin},{key:'archive',label:g.archived?t('恢复'):t('归档'),disabled:!admin},{key:'delete',label:t('删除'),danger:true,disabled:!admin}],onClick:({key}:{key:string})=>{if(key==='delete')remove(g);else doState(g,key==='toggle'?{enabled:!g.enabled}:{archived:!g.archived})}}}
  async function showPublish(a:ToolApi){await act(async()=>setPreview({id:a.id,name:a.display_name||a.name,data:await api<Preview>(`${ROOT}/apis/${a.id}/preview`)}))}
  async function exportGroup(){if(!group)return;await act(async()=>{const value=await api(`${ROOT}/collections/${group.id}/export`);const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download=group.name.replace(/[\\/:*?"<>|]/g,'_')+'-openapi.json';link.click();URL.revokeObjectURL(url);message.success(t('已导出定义，不包含密钥。'))})}
  const errorMessage=error||detail.error||versions.error||calls.error||references.error||(filterPath ? filterError : '');
  const readonly= !admin || !!group?.archived;
  const apiColumns=[{title:t('能力名称'),key:'name',width:225,render:(_:unknown,a:ToolApi)=><div className="connector-identity" title={a.spec.description}><span aria-hidden>{a.spec.method==='POST'?<ApiOutlined/>:<SearchOutlined/>}</span><strong>{a.display_name||a.name}</strong></div>},{title:t('操作类型'),key:'method',width:125,render:(_:unknown,a:ToolApi)=><Tag className={'connector-kind '+(a.spec.method==='POST'?'external':'internal')}>{t(a.spec.method==='POST'?'操作':'查询')}</Tag>},{title:t('方法 / 路径'),key:'path',render:(_:unknown,a:ToolApi)=><span className="tw-wrap">{a.spec.method||'GET'} {a.relative_path}</span>},{title:t('状态'),key:'state',width:165,render:(_:unknown,a:ToolApi)=><Space orientation="vertical" size={3}><StatusLabel status={a.archived || !a.enabled ? 'disabled' : !a.published_version ? 'unpublished' : a.changed ? 'changed' : 'published'}>{a.archived?t('已归档'):!a.enabled?t('已停用'):!a.published_version?t('未发布'):a.changed?t('有未发布修改'):`${t('已发布')} v${a.published_version}`}</StatusLabel>{a.published_version&&a.collection_changed&&<small>{t('公共配置有更新')}</small>}</Space>},{title:t('引用'),key:'refs',width:70,render:(_:unknown,a:ToolApi)=><Button type="link" onClick={()=>void showRefs(group!,a)}>{a.reference_count}</Button>},{title:t('修改时间'),dataIndex:'updated_at',width:160,responsive:['xl' as const],render:(v:string)=>dateTime(v)},{title:t('操作'),key:'actions',width:190,render:(_:unknown,a:ToolApi)=><Space size={0} wrap><Button type="link" disabled={readonly||a.archived} onClick={()=>setEditingApi({value:a})}>{t('编辑')}</Button><Button type="link" disabled={readonly||!a.enabled||a.archived||!group?.enabled||!a.changed} onClick={()=>void showPublish(a)}>{t('发布')}</Button><Dropdown menu={{items:[{key:'test',label:t('调试'),disabled:readonly||!a.enabled||a.archived||!group?.enabled},{key:'toggle',label:a.enabled?t('停用'):t('启用'),disabled:readonly},{key:'archive',label:a.archived?t('恢复'):t('归档'),disabled:readonly},{key:'delete',label:t('删除'),danger:true,disabled:readonly}],onClick:({key})=>{if(key==='test')setTesting(a);else if(key==='delete')remove(group!,a);else doState(group!,key==='toggle'?{enabled:!a.enabled}:{archived:!a.archived},a)}}}><Button type="text" aria-label={t('更多操作')} icon={<EllipsisOutlined/>}/></Dropdown></Space>}];
  return <ConfigProvider theme={consoleTheme}><div className="tools-workspace">{errorMessage&&<Alert type="error" showIcon title={errorText(errorMessage)} action={<Button onClick={refresh}>{t('重试')}</Button>}/>}
    {!groupId ? <ConnectorCatalog admin={admin} revision={catalogRevision} icons={icons} collectionMenu={groupMenu}
      onCreate={() => setEditingGroup({ value: null })} onImport={() => setImporting(true)}
      onManage={collection => go(`/tools/${collection.id}/apis`)}
      onAuthorize={collection => setEditingGroup({ value: collection })}
      onCopy={collection => setEditingGroup({ value: collection, copy: true })}
      onReferences={collection => void showRefs(collection)} />:<><Button type="text" icon={<ArrowLeftOutlined/>} onClick={()=>go('/tools')}>{t('返回连接器中心')}</Button>{group?<><ConnectorOverview collection={group} icon={icons[group.icon]||icons.api} readonly={readonly}
      lastTest={lastTests[group.id]} menu={groupMenu(group)}
      onConfigure={()=>go(`/tools/${group.id}/connection`)}
      onTest={()=>{setTestId(undefined);setTestPicker(true);}}
      onReferences={()=>go(`/tools/${group.id}/references`)} />{(!group.enabled||group.archived)&&<Alert type="warning" title={group.archived?t('工具集已归档，恢复后可以编辑和调用。'):t('工具集已停用，集内 API 无法执行。')}/>}<Tabs className="connector-detail-tabs" activeKey={tab} onChange={key=>go(`/tools/${group.id}/${key}`)} items={[{key:'apis',label:t('能力列表')},{key:'connection',label:t('连接配置')},{key:'versions',label:t('发布历史')},{key:'calls',label:t('调用记录')},{key:'references',label:t('引用关系')}]}/>{tab==='apis'?<>
      <div className="connector-toolbar">
        <SearchField placeholder={t('搜索能力名称')} value={search} enterButton={t('搜索')} onChange={e=>setSearch(e.target.value)} onSearch={value=>{setQuery(value);setPage(1)}} />
        <Select allowClear aria-label={t('能力类型')} placeholder={t('能力类型')} value={method} onChange={value=>{setMethod(value);setPage(1)}}
          options={[{value:'GET',label:t('查询')},{value:'POST',label:t('操作')}]} />
        <Select allowClear aria-label={t('状态')} placeholder={t('状态')} value={abilityStatus} onChange={value=>{setAbilityStatus(value);setIncludeArchived(value==='archived');setPage(1)}}
          options={[{value:'published',label:t('已发布')},{value:'unpublished',label:t('未发布')},{value:'changed',label:t('有未发布修改')},{value:'disabled',label:t('已停用')},{value:'archived',label:t('已归档')}]} />
        <Button icon={<ReloadOutlined/>} onClick={()=>{setSearch('');setQuery('');setMethod(undefined);setAbilityStatus(undefined);setIncludeArchived(false);setPage(1)}}>{t('重置')}</Button>
        <Space className="connector-create" size={4}>
          <Button type="primary" aria-label={t('新增能力')} icon={<PlusOutlined/>} disabled={readonly} onClick={()=>setEditingApi({value:null})}>{t('新增能力')}</Button>
          <Button icon={<ImportOutlined/>} disabled={readonly} aria-label={t('导入')} title={t('导入')} onClick={()=>setImporting(true)}/>
          <Button icon={<ExportOutlined/>} disabled={!admin} aria-label={t('导出')} title={t('导出')} onClick={()=>void exportGroup()}/>
        </Space>
      </div>
      <Table className="connector-table connector-capabilities" rowKey="id" dataSource={abilityRows} columns={apiColumns}
        loading={detail.loading||busy||!!filterPath&&!filterError&&filtered?.path!==filterPath} scroll={{x:900}} pagination={false}
        locale={{emptyText:<Empty description={t('暂无数据')}/>}}/>
      <div className="connector-pagination"><span>{t('共 {{count}} 条能力',{count:abilityTotal})}</span>
        <Pagination current={abilityPage} pageSize={10} total={abilityTotal} showSizeChanger={false} onChange={setPage}/></div>
    </>:tab==='connection'?<section className="connector-detail-panel">
      <Descriptions title={t('连接配置')} extra={<Button disabled={readonly} onClick={()=>setEditingGroup({value:group})}>{t('编辑连接器')}</Button>}
        items={[{key:'url',label:t('服务地址'),children:group.spec.url},{key:'protocol',label:t('协议类型'),children:t('HTTP / OpenAPI')},
          {key:'auth',label:t('鉴权方式'),children:group.spec.auth_kind==='bearer'?'Bearer Token':group.spec.auth_kind==='api_key'?'API Key':group.spec.auth_kind==='custom'?t('自定义鉴权请求头'):t('无需鉴权')},
          {key:'credential',label:t('凭证状态'),children:t(connectorCredential(group))}]}/>
    </section>:tab==='references'?<Table className="connector-table" rowKey={row=>`${row.agent_id}-${row.version}-${row.tool_id}`}
      loading={references.loading} dataSource={references.data ?? []} scroll={{x:650}} columns={[
        {title:t('Agent 名称'),render:(_,row)=><a href={`#/agents/${row.agent_id}/config`}>{row.agent_name}</a>},
        {title:t('能力名称'),render:(_,row)=>row.display_name||row.tool_name},
        {title:t('版本'),dataIndex:'version',render:value=>'v'+value},
        {title:t('状态'),render:(_,row)=>t(row.is_current?'当前发布引用':'历史版本引用')},
      ]}/>:tab==='versions'?<><div className="tw-toolbar rc-surface rc-toolbar ui-filterbar"><Select allowClear showSearch filterOption={false} onSearch={setVersionSearch} aria-label={t('筛选 API')} placeholder={t('筛选 API')} value={toolFilter||undefined} onChange={v=>{setToolFilter(v||'');setPage(1)}} options={detail.data?.items.map(a=>({value:a.id,label:a.display_name||a.name}))}/></div><Table rowKey={v=>`${v.tool_id}-${v.version}`} dataSource={versions.data?.items} loading={versions.loading} scroll={{x:600}} pagination={{current:page,pageSize:20,total:versions.data?.total,showSizeChanger:false,onChange:setPage}} columns={[{title:t('API 名称'),dataIndex:'display_name'},{title:t('版本'),dataIndex:'version',render:v=>'v'+v},{title:t('发布时间'),dataIndex:'created_at',render:dateTime},{title:t('操作'),render:(_,v)=><Button type="link" onClick={()=>setVersion(v)}>{t('查看变更')}</Button>}]}/></>:<><div className="tw-toolbar rc-surface rc-toolbar ui-filterbar"><SearchField aria-label={t('API 调用标识')} placeholder={t('API 调用标识')} value={search} onChange={e=>setSearch(e.target.value)} onSearch={v=>{setQuery(v);setPage(1)}}/><Select aria-label={t('调用状态')} value={callStatus} onChange={v=>{setCallStatus(v);setPage(1)}} options={['','succeeded','failed','cancelled','requires_confirmation'].map(v=>({value:v,label:v?statusLabel(v):t('全部状态')}))}/><Input aria-label={t('开始时间')} type="datetime-local" value={from} onChange={e=>{setFrom(e.target.value);setPage(1)}}/><Input aria-label={t('结束时间')} type="datetime-local" value={to} onChange={e=>{setTo(e.target.value);setPage(1)}}/></div><Table rowKey="id" dataSource={calls.data?.items} loading={calls.loading} scroll={{x:720}} pagination={{current:page,pageSize:20,total:calls.data?.total,showSizeChanger:false,onChange:setPage}} columns={[{title:t('API 名称'),dataIndex:'display_name'},{title:t('版本'),dataIndex:'tool_version',render:v=>v?'v'+v:'—'},{title:t('结果'),render:(_,r)=><div><StatusLabel status={r.status}>{statusLabel(r.status)}</StatusLabel>{r.error_code&&<small>{r.error_code}</small>}</div>},{title:t('耗时'),dataIndex:'duration_ms',render:v=>`${v} ms`},{title:t('调用时间'),dataIndex:'created_at',render:dateTime},{title:t('关联运行'),render:(_,r)=>r.run_id?<Button type="link" onClick={()=>setRun(r.run_id)}>{r.run_id.slice(0,8)}</Button>:'—'}]}/></>}</>:detail.loading?<Spin/>:null}</>}
    {editingGroup&&<CollectionEditor key={(editingGroup.value?.id||'new')+!!editingGroup.copy} {...editingGroup} onClose={()=>setEditingGroup(null)} onSaved={id=>{setEditingGroup(null);go(`/tools/${id}/apis`);refresh();message.success(t('已保存'))}}/>}
    {editingApi&&group&&<ApiEditor key={editingApi.value?.id||'new'} group={group} value={editingApi.value} onClose={()=>setEditingApi(null)} onSaved={()=>{setEditingApi(null);refresh();message.success(t('草稿已保存'))}}/>}
    {importing&&<ImportDialog group={group} onClose={()=>setImporting(false)} onSaved={id=>{setImporting(false);go(`/tools/${id}/apis`);refresh()}}/>}
    {testing&&group&&<TestDialog group={group} value={testing} onClose={()=>setTesting(null)} onLiveTest={()=>setLastTests(value=>({...value,[group.id]:new Date().toISOString()}))}/>}
    {testPicker&&group&&<Modal open title={t('测试连接')} onCancel={()=>setTestPicker(false)} okText={t('调试 API')}
      okButtonProps={{disabled:!testable.some(ability=>ability.id===testId)}} onOk={()=>{
        setTesting(testable.find(ability=>ability.id===testId)??null);setTestPicker(false);
      }}>
      {testOptions.error&&<Alert type="error" title={errorText(testOptions.error)}/>}
      <Select className="connector-test-select" aria-label={t('选择测试能力')} placeholder={t('选择测试能力')}
        value={testId} onChange={setTestId} loading={testOptions.loading}
        options={testable.map(ability=>({value:ability.id,label:`${ability.spec.method || 'GET'} ${ability.display_name || ability.name}`}))}/>
    </Modal>}
    <Modal open={refs!==null} width={800} title={t('Agent 引用')} onCancel={()=>setRefs(null)} footer={<Button onClick={()=>setRefs(null)}>{t('关闭')}</Button>}><Tabs activeKey={refView} onChange={setRefView} items={[{key:'current',label:t('当前发布引用')},{key:'history',label:t('历史版本引用')}]}/><Table rowKey={r=>`${r.agent_id}-${r.version}-${r.tool_id}`} dataSource={refs?.filter(r=>refView==='current'?r.is_current:!r.is_current)} pagination={{pageSize:8}} columns={[{title:t('Agent 名称'),render:(_,r)=><a href={`#/agents/${r.agent_id}/config`}>{r.agent_name}</a>},{title:t('版本'),dataIndex:'version',render:v=>'v'+v},{title:t('API 名称'),render:(_,r)=>r.display_name||r.tool_name}]}/></Modal>
    <Modal open={!!preview} width={850} title={`${t('发布确认')} · ${preview?.name||''}`} onCancel={()=>setPreview(null)} confirmLoading={busy} okText={t('确认发布')} cancelText={t('取消')} onOk={()=>void act(async()=>{if(preview){await post(`${ROOT}/apis/${preview.id}/publish`,{revision:preview.data.revision,collection_revision:preview.data.collection_revision});setPreview(null);refresh();message.success(t('已发布；重新发布 Agent 后采用新工具版本'))}})}>{preview&&<><Alert type="info" title={t('本次发布不会自动更新已有 Agent，请在 Agent 管理中重新发布。')}/><Diff changes={preview.data.changes}/><p className="tw-base-info">{t('当前引用 Agent')}：{new Set(preview.data.references.filter(r=>r.is_current).map(r=>r.agent_id)).size}</p></>}</Modal>
    <Modal open={!!version} width={850} title={`${t('版本变更')} · v${version?.version||''}`} onCancel={()=>setVersion(null)} footer={<Button onClick={()=>setVersion(null)}>{t('关闭')}</Button>}>{version&&<Diff changes={version.changes}/>}</Modal>
    <Modal open={!!run} width={850} title={t('关联运行')} onCancel={()=>setRun(null)} footer={<Button onClick={()=>setRun(null)}>{t('关闭')}</Button>}><Trace runId={run}/></Modal>
  </div></ConfigProvider>;
}
