import { useRef, useState } from 'react';
import { AppstoreOutlined, ArrowLeftOutlined, ClockCircleOutlined, EditOutlined, ProfileOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Descriptions, Form, Input, Radio, Select, Table, Tabs, Tag } from 'antd';
import { dateTime, t } from '../../i18n/index';
import { api, post, type AvatarResult } from '../../shared/api/client';
import { Alert, useAccess, useAction, useResource } from '../../shared/components/ui';
import { AvatarImage } from '../../shared/components/AvatarImage';
import { AvatarEditor } from '../../shared/components/AvatarEditor';
import type { DispatchMode, TeamDetail, TeamTask } from './employeeTeamTypes';
import { TeamTaskControls, readinessText } from './TeamTaskCenter';
import './employee-team-detail.css';

function TeamTasks({ team, refresh }: { team: TeamDetail; refresh: () => Promise<void> }) {
  const permitted = useAccess().permissions.includes('team.task.submit');
  const action = useAction();
  const tasks = useResource<TeamTask[]>('/ai-teams/' + team.id + '/tasks', 3000);
  const [timeout, setTimeoutMinutes] = useState(60);
  const [content, setContent] = useState('');
  const [mode, setMode] = useState<DispatchMode>('single');
  const [ids, setIds] = useState<string[]>([]);
  const [instructions, setInstructions] = useState<Record<string,string>>({});
  const request = useRef<{ id: string; signature: string } | null>(null);
  const selected = ids.map(id => team.members.find(member => member.agent_id === id));
  const assignments = mode === 'single' ? [] : ids.map(agent_id => ({
    agent_id, instruction: instructions[agent_id]?.trim() ?? '',
  }));
  const available = team.executor_eligible && (mode === 'single' ||
    (assignments.length > 0 && content.trim().length <= 5000 &&
      assignments.every((item, index) => item.instruction && selected[index]?.executor_eligible)));

  function submit() {
    const message = content.trim();
    if (!message || !available || !permitted) return;
    const body = { content: message, timeout_minutes: timeout, mode, assignments, team_revision: team.revision };
    const signature = JSON.stringify(body);
    if (request.current?.signature !== signature) {
      request.current = { id: crypto.randomUUID(), signature };
    }
    const payload = { ...body, id: request.current.id };
    void action.run(async () => {
      try {
        await post<TeamTask>('/ai-teams/' + team.id + '/tasks', payload);
      } catch (error) {
        if (error instanceof Error && /ai_team_(executor|codex|revision|member)|no_verified_worker|tenant_not_allowed|codex_/.test(error.message)) {
          await refresh();
          throw new Error(t('aiTeams.recheck'));
        }
        throw error;
      }
      setIds([]);
      setInstructions({});
      request.current = null;
      setContent('');
      tasks.refresh();
    }, t('aiTeams.queued'));
  }

  return <article className="etd-panel">
    <Alert error={action.error || tasks.error}/>
    {permitted && <Form layout="vertical" onFinish={submit} disabled={action.busy}>
      <Form.Item label={t('aiTeams.mode')}>
        <Radio.Group value={mode} onChange={event => setMode(event.target.value)}
          options={['single', 'serial', 'parallel'].map(value => ({ value, label: t('aiTeams.' + value) }))}/>
        <p>{t('aiTeams.executor')} · {team.executor_name} · {team.engine_label || '—'}</p>
      </Form.Item>
      {mode !== 'single' && <div className="et-assign">
        <span>{t(mode === 'serial' ? 'aiTeams.sequence' : 'aiTeams.fanout')}</span>
        <Select mode="multiple" aria-label={t('aiTeams.assign')} placeholder={t('aiTeams.assign')}
          value={ids} onChange={setIds} optionFilterProp="label"
          options={team.members.map(member => ({ value: member.agent_id, disabled: !member.executor_eligible,
            label: [member.name, member.role, member.engine_label, !member.executor_eligible && t('aiTeams.blocked')].filter(Boolean).join(' · ') }))}/>
        {ids.map((id, index) => <label key={id}>
          {index + 1}. {selected[index]?.name ?? t('aiTeams.blocked')} · {t('aiTeams.instruction')}
          <Input.TextArea rows={2} maxLength={1000} value={instructions[id] ?? ''}
            onChange={event => setInstructions({ ...instructions, [id]: event.target.value })}/>
        </label>)}
      </div>}
      <Form.Item label={t('aiTeams.taskContent')} htmlFor="team-task-content">
        <Input.TextArea id="team-task-content" value={content} rows={3} showCount maxLength={mode === 'single' ? 8000 : 5000}
          onChange={event => setContent(event.target.value)} disabled={action.busy}/>
      </Form.Item>
      <Form.Item label={t('teamOps.timeout')}>
        <Select value={timeout} onChange={setTimeoutMinutes} options={[5,15,30,60,120,240,720,1440].map(value => ({value,label:String(value)}))}/>
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={action.busy} disabled={!available || !content.trim()}>
        {t('aiTeams.dispatch')}
      </Button>
      {!team.executor_eligible && <p role="status">{readinessText(team.executor_block_reason)}
        <Button type="link" htmlType="button" onClick={() => void action.run(refresh, '')}>{t('teamOps.refresh')}</Button>
      </p>}
    </Form>}
    <div className="etd-heading"><h2>{t('aiTeams.myTasks')}</h2>
      <a href={'#/team-tasks?team=' + team.id}>{t('teamOps.title')} →</a>
    </div>
    <Table<TeamTask> rowKey="id" dataSource={tasks.data ?? []} loading={!tasks.data && tasks.loading}
      pagination={{ pageSize: 10 }} scroll={{ x: 620 }} columns={[
        { title: t('aiTeams.taskContent'), dataIndex: 'content', ellipsis: true },
        { title: t('aiTeams.executor'), dataIndex: 'agent_name' },
        { title: t('aiTeams.mode'), render: (_, row) => <>{t('aiTeams.' + row.mode)}
          {!!row.steps?.length && <small> · {row.steps.filter(step => step.status === 'completed').length}/{row.steps.length}</small>}</> },
        { title: t('状态'), dataIndex: 'status', render: (status: string | null) =>
          <Tag>{status ? t('aiTeams.run.' + status, { defaultValue: status }) : '—'}</Tag> },
        { title: t('创建时间'), dataIndex: 'created_at', render: (value: string) => dateTime(value) },
      ]} expandable={{
        expandedRowRender: row => <div>
          <TeamTaskControls teamId={team.id} task={row} refresh={tasks.refresh}/>
          <div className="et-step"><p>{row.content}</p></div>
          {row.failure && <p role="alert">{t('aiTeams.stopped')} · {t('aiTeams.' + row.failure, { defaultValue: t('aiTeams.run.failed') })}</p>}
          {row.steps?.map((step, index) => <div key={index} className="et-step">
            <strong>{index + 1}. {step.agent_name} · v{step.version} · {t('aiTeams.run.' + step.status)}</strong>
            <span>{step.instruction || t('aiTeams.summary')}</span>
            {step.output && <p>{step.output}</p>}
            {step.conversation_id && <a href={'#/conversations/' + step.conversation_id}>{t('aiTeams.session')}</a>}
          </div>)}
          {!row.steps?.length && <div className="et-step">
            {row.output && <p>{row.output}</p>}
            {row.conversation_id && <a href={'#/conversations/' + row.conversation_id}>{t('aiTeams.session')}</a>}
          </div>}
        </div>,
      }}/>
  </article>;
}

export function EmployeeTeamDetail({ team: initial, apps, onBack, onEdit, onAvatarChanged, startTasks }: {
  startTasks: boolean;
  team: TeamDetail;
  apps: string[];
  onBack: () => void;
  onEdit?: () => void;
  onAvatarChanged?: () => void;
}) {
  const [updated, setUpdated] = useState<TeamDetail>();
  const team = updated && updated.revision >= initial.revision ? updated : initial;
  async function refresh() {
    setUpdated(await api<TeamDetail>('/ai-teams/' + team.id));
  }
  function applyAvatar(result: AvatarResult) {
    setUpdated(previous => ({
      ...(previous && previous.revision >= initial.revision ? previous : initial),
      avatar_url: result.avatar_url,
      avatar_source: result.avatar_source,
    }));
    onAvatarChanged?.();
  }
  const app = team.settings.app_ids.map(id => apps[id]).join(' · ') || apps[4];
  const executor = team.members.find(member => member.agent_id === team.default_agent_id);
  const realtime = team.settings.realtime;
  const available = (m: TeamDetail['members'][number]) => m.executor_eligible ||
    (realtime && m.engine_label === 'ReAct' && m.executor_block_reason === 'ai_team_codex_cli_required');
  const members = <article className="etd-panel">
    <Table<TeamDetail['members'][number]> rowKey="agent_id" dataSource={team.members} scroll={{ x: 620 }} pagination={false}
      columns={[
        { title: t('aiTeams.member'), dataIndex: 'name', render: (name: string, member) =>
          <span className="etd-member"><span className="etd-member-avatar"><AvatarImage url={member.avatar_url} fallback={<UserOutlined/>}/></span>{name}{member.agent_id === team.default_agent_id && <Tag color="blue">{t('aiTeams.executor')}</Tag>}</span> },
        { title: t('aiTeams.role'), dataIndex: 'role' },
        { title: t('aiTeams.responsibility'), dataIndex: 'responsibility' },
        { title: t('aiTeams.engine'), render: (_, member) => <Tag color={available(member) ? 'green' : 'default'}>{member.engine_label || '—'} · {t(available(member) ? 'aiTeams.ready' : 'aiTeams.blocked')}</Tag> },
        { title: t('状态'), render: (_, member) => member.archived ? t('已归档') : !member.work_enabled
          ? t('employeeProfile.disabled') : member.published_version ? t('已发布') : t('未发布') },
      ]}/>
  </article>;

  return <section className="employee-teams etd">
    <div className="etd-heading etd-breadcrumb">
      <Button type="text" icon={<ArrowLeftOutlined/>} onClick={onBack}>{t('团队管理')}</Button>
      {onEdit && <Button icon={<EditOutlined/>} onClick={onEdit}>{t('aiTeams.edit')}</Button>}
    </div>
    <header className="et-hero etd-hero">
      <div className="etd-identity"><AvatarEditor entity="team" id={team.id} url={team.avatar_url} source={team.avatar_source} className="et-icon" disabled={!onEdit} fallback={<TeamOutlined/>} onChanged={applyAvatar} />
        <div><h1>{team.name}</h1><p>{team.description}</p>
          <div className="etd-tags">{team.settings.duties.map(duty => <b key={duty}>{duty}</b>)}</div>
        </div>
      </div>
      <dl className="etd-meta">
        <dt><UserOutlined/> {t('aiTeams.owner')}</dt><dd>{team.owner_name || '—'}</dd>
        <dt><ClockCircleOutlined/> {t('创建时间')}</dt><dd>{dateTime(team.created_at)}</dd>
        <dt><AppstoreOutlined/> {t('aiTeams.business')}</dt><dd>{app}</dd>
      </dl>
    </header>
    <Tabs className="etd-tabs" defaultActiveKey={startTasks && !realtime ? 'tasks' : 'overview'} items={[
      { key: 'overview', label: t('aiTeams.overview'), icon: <AppstoreOutlined/>, children:
        <article className="etd-panel"><Descriptions column={1} items={[
          { key: 'executor', label: t('aiTeams.executor'), children: executor?.name ?? '—' },
          { key: 'engine', label: t('aiTeams.engine'), children: <>{team.engine_label || '—'} · {realtime && executor && available(executor) ? t('实时客服团队') : team.executor_eligible ? t('aiTeams.ready') : readinessText(team.executor_block_reason)}</> },
          { key: 'scope', label: t('aiTeams.scope'), children: team.settings.scope || '—' },
          { key: 'channels', label: t('aiTeams.channels'), children: team.settings.channels.join(' · ') || '—' },
          { key: 'sla', label: 'SLA', children: team.settings.sla || '—' },
        ]}/></article> },
      { key: 'members', label: t('aiTeams.members'), icon: <TeamOutlined/>, children: members },
      { key: 'settings', label: t('aiTeams.settings'), children: <article className="etd-panel">
        <h2>{t('aiTeams.executor')} · {executor?.name || '—'}</h2>
        {realtime ? <p>{t('在服务应用的业务规则中配置接待团队和委派关键词，发布后生效。')}</p> :
          <><p>{t('aiTeams.cliHint')}</p><p>{t('aiTeams.sequence')}</p><p>{t('aiTeams.fanout')}</p></>}
        {onEdit && <Button onClick={onEdit}>{t('aiTeams.edit')}</Button>}
      </article> },
      { key: 'tasks', disabled: !!realtime, label: t('aiTeams.tasks'), icon: <ProfileOutlined/>, children: <TeamTasks team={team} refresh={refresh}/> },
    ]}/>
  </section>;
}
