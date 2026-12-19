import { useEffect, useRef, useState } from 'react';
import { ClockCircleOutlined, ReloadOutlined, TeamOutlined } from '@ant-design/icons';
import { Button, Checkbox, DatePicker, Drawer, Input, Popconfirm, Select, Space, Table, Tag, Timeline } from 'antd';
import { dateTime, t } from '../../i18n/index';
import { post } from '../../shared/api/client';
import { Alert, useAccess, useAction, useResource } from '../../shared/components/ui';
import type { TeamSummary, TeamTask } from './employeeTeamTypes';
import './team-task-center.css';

interface Summary {
  id: string;
  team_id: string;
  team_name: string;
  mine: boolean;
  preview?: string;
  mode: string;
  agent_name: string;
  status: string;
  created_at: string;
  operation: string;
}

const states = ['queued', 'running', 'cancelling', 'completed', 'failed', 'cancelled', 'timed_out'];
const active = (state: string | null) => state === 'queued' || state === 'running';
const stateTag = (state: string | null) => <Tag color={state === 'completed' ? 'success' :
  active(state) ? 'processing' : state === 'failed' || state === 'timed_out' ? 'error' : 'default'}>
  {state ? t('aiTeams.run.' + state, { defaultValue: state }) : '—'}
</Tag>;

export function readinessText(reason: string | null) {
  return reason ? t('teamOps.' + reason, { defaultValue: t('aiTeams.' + reason, { defaultValue: t('aiTeams.unavailable') }) }) : t('aiTeams.unavailable');
}

function taskPath(team: string, task: string) {
  return '/ai-teams/' + team + '/tasks/' + task;
}

export interface TeamTaskControlProps {
  teamId: string;
  task: TeamTask;
  refresh: () => void;
  open?: (id: string) => void;
}

export function TeamTaskControls({teamId, task, refresh, open}: TeamTaskControlProps) {
  const permitted = useAccess().permissions.includes('team.task.control');
  const action = useAction();
  const request = useRef<{key: string; id: string} | null>(null);
  function control(kind: string) {
    const key = task.id + kind;
    if (request.current?.key !== key) request.current = {key, id: crypto.randomUUID()};
    const body = {action: kind, id: request.current.id};
    void action.run(async () => {
      const saved = await post<TeamTask>(taskPath(teamId, task.id) + '/control', body).catch((error: unknown) => {
        const code = error instanceof Error ? error.message.split(' · ')[1] : undefined;
        if (code && /^[a-z_]+$/.test(code)) {
          throw new Error(t('teamOps.' + code, { defaultValue: t('aiTeams.' + code, {defaultValue: code}) }));
        }
        throw error;
      });
      request.current = null;
      refresh();
      open?.(saved.id);
    }, t(kind === 'cancel' ? 'teamOps.cancelSent' : 'aiTeams.queued'));
  }
  const actions = task.failure === 'cancellation_unconfirmed' ? [] : active(task.status) ? ['cancel'] : task.status === 'completed' ? ['rerun'] :
    ['failed','timed_out','cancelled'].includes(task.status ?? '') ? (task.executor_id ? ['retry','rerun'] : ['rerun']) : [];
  return <>
    <Space wrap>
      {permitted && actions.map(kind => <Popconfirm key={kind} title={t('teamOps.' + kind + 'Confirm')}
        onConfirm={() => control(kind)} disabled={action.busy}>
        <Button danger={kind === 'cancel'} disabled={action.busy}>{t('teamOps.' + kind)}</Button>
      </Popconfirm>)}
      {!open && <a href={'#/team-tasks?team=' + teamId + '&task=' + task.id}>{t('teamOps.detail')}</a>}
      {task.previous_id && <a href={'#/team-tasks?team=' + teamId + '&task=' + task.previous_id}>{t('teamOps.previous')}</a>}
    </Space>
    <Alert error={action.error}/>
  </>;
}

function saveResult(task: TeamTask) {
  if (!task.output) return;
  const url = URL.createObjectURL(new Blob([task.output], { type: 'text/plain;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'team-' + task.id + '.txt';
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function TaskDrawer({team, id, close, changed}: {team: string; id: string; close: () => void; changed: (id: string) => void}) {
  const resource = useResource<TeamTask>(taskPath(team,id), 3500);
  const task = resource.data;
  return <Drawer open onClose={close} size={720} title={t('teamOps.detail')} loading={!task && resource.loading}>
    <Alert error={resource.error}/>
    {task && <>
      <div className="tc-caption">{task.id}</div>
      <Space wrap>{stateTag(task.status)}{task.agent_name} · {t('aiTeams.' + task.mode)} · {dateTime(task.created_at)}</Space>
      {task.deadline_at && <p><ClockCircleOutlined/> {t('teamOps.deadline')} · {dateTime(task.deadline_at)}</p>}
      <TeamTaskControls task={task} teamId={team} refresh={resource.refresh} open={changed}/>
      <h3>{t('aiTeams.taskContent')}</h3><p className="tc-copy">{task.content}</p>
      {task.failure && <p className="tc-error">{t(task.failure === 'timeout' ? 'teamOps.expired' : 'teamOps.' + task.failure, { defaultValue: t('aiTeams.' + task.failure, { defaultValue: task.failure }) })}</p>}
      <div className="tc-heading"><h3>{t('teamOps.result')}</h3>
        {task.output && <Button type="link" onClick={() => saveResult(task)}>{t('teamOps.download')}</Button>}
      </div>
      <div className="tc-result">{task.output ? <p className="tc-copy">{task.output}</p> : '—'}
        {task.conversation_id && <a href={'#/conversations/' + task.conversation_id}>{t('aiTeams.session')}</a>}
      </div>
      {!!task.steps?.length && <><h3>{t('teamOps.steps')}</h3>
        {task.steps.map((step,index) => <details className="tc-step" key={index}>
          <summary>{index+1}. {step.agent_name} · v{step.version} {stateTag(step.status)}
            {step.reused && <Tag>{t('teamOps.reused')}</Tag>}{!step.instruction && t('aiTeams.summary')}</summary>
          <p>{step.instruction}</p><p className="tc-copy">{step.output || step.error_code || '—'}</p>
          {step.conversation_id && <a href={'#/conversations/' + step.conversation_id}>{t('aiTeams.session')}</a>}
        </details>)}</>}
      <h3>{t('teamOps.events')}</h3>
      <Timeline items={task.events?.map(event => ({
        content: <span>{dateTime(event.created_at)} · {task.steps?.find(s => s.run_id === event.run_id)?.agent_name ?? task.agent_name} · {event.type}</span>
      }))}/>
    </>}
  </Drawer>;
}

export function TeamTaskCenter({route}: {route: string}) {
  const query = new URLSearchParams(route.split('?')[1]);
  const initialTeam = query.get('team') || undefined;
  const initialTask = query.get('task') || undefined;
  const [team,setTeam] = useState(initialTeam);
  const [selected,select] = useState<{team:string; id:string}>();
  const [employee,setEmployee] = useState('');
  const [status,setStatus] = useState<string>();
  const [managed,setManaged] = useState(false);
  const [dates,setDates] = useState<string[]>([]);
  const [page,setPage] = useState(1);
  useEffect(() => {
    setTeam(initialTeam);
    setPage(1);
    select(initialTeam && initialTask ? {team:initialTeam,id:initialTask} : undefined);
  },[initialTeam,initialTask]);
  const teams = useResource<TeamSummary[]>('/ai-teams');
  const params = new URLSearchParams({page:String(page), size:'20',managed:String(managed)});
  if (team) params.set('team',team);
  if (employee) params.set('employee',employee);
  if (status) params.set('status',status);
  if (dates.length) { params.set('start',dates[0]); params.set('end',dates[1]); }
  const list = useResource<{items:Summary[];total:number}>('/team-tasks?' + params, 5000);
  return <section className="tc-center">
    <header><div><h1><TeamOutlined/> {t('teamOps.title')}</h1><p>{t('teamOps.subtitle')}</p></div>
      <Button icon={<ReloadOutlined/>} onClick={list.refresh}>{t('teamOps.refresh')}</Button>
    </header>
    <Space wrap>
      <Select showSearch allowClear optionFilterProp="label" placeholder={t('aiTeams.all')} aria-label={t('aiTeams.all')}
        options={teams.data?.map(row => ({label:row.name,value:row.id}))} value={team} onChange={value => {setTeam(value); setPage(1);}}/>
      <Input.Search allowClear placeholder={t('teamOps.employee')} onSearch={value => {setEmployee(value.trim()); setPage(1);}}/>
      <Select allowClear placeholder={t('状态')} aria-label={t('状态')} value={status} options={states.map(value => ({value,label:t('aiTeams.run.' + value)}))}
        onChange={value => {setStatus(value); setPage(1);}}/>
      <DatePicker.RangePicker onChange={values => { setPage(1); setDates(values?.[0] && values[1] ?
        [values[0].startOf('day').toISOString(),values[1].add(1,'day').startOf('day').toISOString()] : []); }}/>
      <Checkbox checked={managed} onChange={event => {setManaged(event.target.checked);setPage(1);}}>{t('teamOps.managed')}</Checkbox>
    </Space>
    <Alert error={list.error || teams.error}/>
    <Table<Summary> scroll={{x:1060}} rowKey={row => row.team_id + row.id + row.created_at} dataSource={list.data?.items || []} loading={list.loading}
      pagination={{current:page, pageSize:20, total:list.data?.total || 0,showSizeChanger:false,onChange:setPage}}
      columns={[
        {title:t('teamOps.id'),render:(_,row) => row.mine ? <Button type="link" onClick={() => select({team:row.team_id,id:row.id})}>{row.id.slice(0,8)}</Button> : row.id.slice(0,8)},
        {title:t('aiTeams.taskContent'),ellipsis:true,render:(_,row) => row.preview || '—'},
        {title:t('团队管理'),render:(_,row) => <a href={'#/employee-teams/' + row.team_id + '/tasks'}>{row.team_name}</a>},
        {title:t('aiTeams.executor'),dataIndex:'agent_name'},
        {title:t('aiTeams.mode'),render:(_,row) => <>{t('aiTeams.' + row.mode)} {row.operation !== 'submit' && <Tag>{t('teamOps.' + row.operation)}</Tag>}</>},
        {title:t('状态'),dataIndex:'status',render:stateTag},
        {title:t('创建时间'),dataIndex:'created_at',render:(value:string) => dateTime(value)},
        {title:t('teamOps.detail'),render:(_,row) => row.mine ? <Button onClick={() => select({team:row.team_id,id:row.id})}>{t('teamOps.detail')}</Button> : t('teamOps.progressOnly')},
      ]}/>
    {selected && <TaskDrawer key={selected.team+selected.id} {...selected} close={() => {select(undefined); if (initialTask) window.location.hash='/team-tasks?team='+selected.team;}}
      changed={id => {list.refresh(); select({...selected,id});}}/>}
  </section>;
}
