import { useEffect, useState } from 'react';
import { Alert, Avatar, Button, DatePicker, Descriptions, Drawer, Input, Segmented, Select, Table, Tag } from 'antd';
import {
  AppstoreOutlined, ClockCircleOutlined, EditOutlined, MinusCircleOutlined, PlusCircleOutlined,
  ReloadOutlined, SafetyCertificateOutlined, SearchOutlined, TeamOutlined, DeploymentUnitOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { useTranslation } from 'react-i18next';
import { dateTime } from '../../i18n';
import {
  authorizationChanges, type ChangePage, type AuthorizationEvent,
} from '../../shared/api/authorizationGovernance';
import { GovernancePanel } from './GovernancePanel';

export interface AuditConsoleProps {
  workspace: string;
  member?: string;
  onClearMember: () => void;
  onMemberOpen: (id: string) => void;
}

function defaults() {
  const today = dayjs().startOf('day');
  return {
    start: today.subtract(29, 'day'), end: today,
    actor: '', target: '', operation: '', category: '', page: 1, size: 10,
  };
}

const metrics = [
  ['total', <DeploymentUnitOutlined />], ['members', <TeamOutlined />],
  ['roles', <SafetyCertificateOutlined />], ['resources', <AppstoreOutlined />],
] as const;

export function AuditConsole({ workspace, member, onClearMember, onMemberOpen }: AuditConsoleProps) {
  const { t } = useTranslation();
  const [stream, setStream] = useState('changes');
  const [query, setQuery] = useState(defaults);
  const [draft, setDraft] = useState(query);
  const [data, setData] = useState<ChangePage>();
  const [failed, setFailed] = useState(false);
  const [selected, setSelected] = useState<AuthorizationEvent>();
  const operation = (name: string) => t('permission.' + name, {defaultValue:name});
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    const {start, end, page, size, ...filters} = query;
    setData(undefined);
    setLoading(true);
    setFailed(false);
    setSelected(undefined);
    const params = new URLSearchParams({
      ...filters, start: start.toISOString(), end: end.add(1,'day').toISOString(),
      page: String(page), size: String(size), ...(member ? { member } : {}),
    });
    void authorizationChanges(workspace, params, controller.signal)
      .then(value => { if (!controller.signal.aborted) setData(value); })
      .catch(() => { if (!controller.signal.aborted) { setData(undefined); setFailed(true); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [workspace, query, member]);

  function describe(event: AuthorizationEvent) {
    const d = event.delta;
    if (event.person) return event.person + ' · ' + operation(event.action) + ' · ' + event.target;
    if (d.previous && d.current) return [d.previous, d.current].map(items => Array.isArray(items) ? items.join(', ') || '—' : items).join(' → ');
    if (d.before && d.after && d.before !== d.after) return d.before + ' → ' + d.after;
    if (d.newName && d.newName !== d.oldName) return d.oldName + ' → ' + d.newName;
    if (d.oldEnabled !== d.newEnabled) return d.newEnabled === 'true' ? t('permission.enabled') : t('permission.disabled');
    if (d.operation) return [d.effect,d.operation,d.version].filter(Boolean).join(' · ');
    if (d.count && d.count !== '0') return operation(event.action) + ' · ' + t('permission.people {{count}}',{count:Number(d.count)});
    return [operation(event.action), d.after || event.target].join(' · ');
  }

  return <section className="authz-audit">
    <div className="audit-switch">
      <small>{Intl.DateTimeFormat().resolvedOptions().timeZone}</small>
      <Segmented value={stream} onChange={setStream} options={[
        {value:'changes',label:t('permission.changes')},
        {value:'decisions',label:t('governance.decisions')},
      ]} />
      {member && stream === 'changes' && <Tag closable onClose={onClearMember}>
        <Button size="small" type="link" onClick={() => onMemberOpen(member)}>{t('permission.history')}</Button>
      </Tag>}
    </div>
    {stream === 'decisions' ? <GovernancePanel decisionWorkspace={workspace} /> : <>
      <div aria-live="polite" className="audit-metrics">{metrics.map(([key, icon]) => {
        const category = key === 'total' ? '' : key;
        return <button key={key} type="button" aria-pressed={query.category === category} onClick={() => {
          setDraft({...draft, category}); setQuery({...query, category, page:1});
        }}>
          <span className="audit-symbol">{icon}</span>
          <span>{operation(key === 'total' ? key : 'metric.' + key)}<strong>{loading ? '—' : data?.[key] ?? '—'}</strong>
            <small>{query.start.format('MM/DD')} – {query.end.format('MM/DD')}</small>
          </span>
        </button>;
      })}</div>
      <form className="audit-filter" onSubmit={e => {e.preventDefault(); setQuery({...draft, page:1, size:query.size});}}>
        <DatePicker.RangePicker allowClear={false} aria-label={t('permission.time')} value={[draft.start,draft.end]}
          onChange={dates => {if (dates?.[0] && dates[1]) setDraft({...draft,start:dates[0],end:dates[1]});}} />
        <Select aria-label={t('permission.operation')} allowClear placeholder={t('permission.operation')}
          value={draft.operation || undefined} onChange={value => setDraft({...draft,operation:value || ''})}
          options={data?.operations.map(value => ({value,label:operation(value)}))} />
        {(['target','actor'] as const).map(key => <Input key={key} allowClear maxLength={100}
          aria-label={operation(key)} placeholder={operation(key)} value={draft[key]}
          onChange={e => setDraft({...draft,[key]:e.target.value})}/>)}
        <Button type="primary" htmlType="submit" icon={<SearchOutlined />}>{t('permission.query')}</Button>
        <Button icon={<ReloadOutlined />} onClick={() => {const next=defaults();setQuery(next);setDraft(next);if(member)onClearMember();}}>{t('permission.reset')}</Button>
      </form>
      {data?.complete === false && <Alert type="warning" showIcon title={t('permission.historyIncomplete')} />}
      {failed ? <Alert type="error" showIcon title={t('governance.failed')}
        action={<Button onClick={() => setQuery({...query})}>{t('重试')}</Button>} /> :
      <Table<AuthorizationEvent> className="audit-events" rowKey="id" loading={loading}
        dataSource={data?.items} scroll={{x:960}} size="middle"
        onRow={event => ({onClick:() => setSelected(event)})}
        pagination={data?.complete === false ? false : {current:query.page,pageSize:query.size,total:data?.total ?? undefined,showSizeChanger:true,
          showTotal:total => t('permission.records {{total}}',{total}),
          onChange:(page,size) => setQuery({...query,page,size})}}
        columns={[
          {title:t('permission.time'),dataIndex:'created_at',width:198,render:value => <><ClockCircleOutlined /> {dateTime(value)}</>},
          {title:t('permission.actor'),dataIndex:'actor',width:155,ellipsis:true,render:(actor:string) => <><Avatar size={26}>{actor.slice(0,1)}</Avatar> {actor}</>},
          {title:t('permission.operation'),dataIndex:'action',width:172,render:(action:string) => <>
            {/remove|revoke|retire|unassign/.test(action) ? <MinusCircleOutlined style={{color:'#ce3646'}}/> :
              /create|add|assign|batch/.test(action) ? <PlusCircleOutlined style={{color:'#11984e'}}/> : <EditOutlined style={{color:'#246aec'}}/>} {operation(action)}</>},
          {title:t('permission.target'),dataIndex:'target',ellipsis:true,width:178},
          {title:t('permission.detail'),ellipsis:true,render:(_,event) => describe(event)},
          {title:t('permission.status'),width:84,render:() => <Tag color="green">{t('permission.success')}</Tag>},
          {width:52,render:(_,event) => <Button type="text" aria-label={t('permission.detail')} onClick={() => setSelected(event)}>•••</Button>},
        ]}/>}
      {data?.complete === false && <div className="audit-switch">
        <Button disabled={query.page === 1} onClick={() => setQuery({...query,page:query.page-1})}>{t('workspaceAuthorization.previous')}</Button>
        <Button disabled={!data.has_more} onClick={() => setQuery({...query,page:query.page+1})}>{t('workspaceAuthorization.next')}</Button>
      </div>}
      <Drawer size="min(100vw, 480px)" title={t('permission.detail')} open={!!selected} onClose={() => setSelected(undefined)}>
        {selected && <Descriptions column={1} size="small" bordered items={Object.entries({
          time:dateTime(selected.created_at),actor:selected.actor,operation:operation(selected.action),
          target:selected.target,resource:selected.resource,workspace,...selected.delta,
        }).map(([key,value]) => ({key,label:operation(key),children:Array.isArray(value) ? value.join(' · ') : value}))} />}
      </Drawer>
    </>}
  </section>;
}
