import { useRef, useState } from 'react';
import { AppstoreOutlined, ArrowLeftOutlined, ClockCircleOutlined, EditOutlined, ProfileOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Button, Descriptions, Form, Input, Table, Tabs, Tag } from 'antd';
import { dateTime, t } from '../../i18n/index';
import { post } from '../../shared/api/client';
import { Alert, useAccess, useAction, useResource } from '../../shared/components/ui';
import type { TeamDetail, TeamTask } from './employeeTeamTypes';
import './employee-team-detail.css';

function TeamTasks({ team }: { team: TeamDetail }) {
  const { operator } = useAccess();
  const action = useAction();
  const tasks = useResource<TeamTask[]>('/ai-teams/' + team.id + '/tasks', 3000);
  const [content, setContent] = useState('');
  const request = useRef<{ id: string; content: string } | null>(null);
  const executor = team.members.find(member => member.agent_id === team.default_agent_id);
  const available = executor && !executor.archived && executor.work_enabled && !!executor.published_version;

  function submit() {
    const message = content.trim();
    if (!message || !available || !operator) return;
    if (request.current?.content !== message) {
      request.current = { id: crypto.randomUUID(), content: message };
    }
    const payload = request.current;
    void action.run(async () => {
      await post<TeamTask>('/ai-teams/' + team.id + '/tasks', payload);
      request.current = null;
      setContent('');
      tasks.refresh();
    }, t('aiTeams.queued'));
  }

  return <article className="etd-panel">
    <Alert error={action.error || tasks.error} notice={action.notice}/>
    {operator && <Form layout="vertical" onFinish={submit}>
      <Form.Item label={t('aiTeams.taskContent')} htmlFor="team-task-content">
        <Input.TextArea id="team-task-content" value={content} rows={3} maxLength={8000}
          onChange={event => setContent(event.target.value)} disabled={action.busy}/>
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={action.busy} disabled={!available || !content.trim()}>
        {t('aiTeams.dispatch')}
      </Button>
      {!available && <p role="status">{t('aiTeams.unavailable')}</p>}
    </Form>}
    <h2>{t('aiTeams.myTasks')}</h2>
    <Table<TeamTask> rowKey="id" dataSource={tasks.data ?? []} loading={!tasks.data && tasks.loading}
      pagination={{ pageSize: 10 }} scroll={{ x: 620 }} columns={[
        { title: t('aiTeams.taskContent'), dataIndex: 'content', ellipsis: true },
        { title: t('aiTeams.executor'), dataIndex: 'agent_name' },
        { title: t('状态'), dataIndex: 'status', render: (status: string | null) =>
          <Tag>{status ? t('aiTeams.run.' + status, { defaultValue: status }) : '—'}</Tag> },
        { title: t('创建时间'), dataIndex: 'created_at', render: (value: string) => dateTime(value) },
      ]} expandable={{
        rowExpandable: row => !!row.output,
        expandedRowRender: row => <p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{row.output}</p>,
      }}/>
  </article>;
}

export function EmployeeTeamDetail({ team, apps, onBack, onEdit }: {
  team: TeamDetail;
  apps: string[];
  onBack: () => void;
  onEdit?: () => void;
}) {
  const app = team.settings.app_ids.map(id => apps[id]).join(' · ') || apps[4];
  const executor = team.members.find(member => member.agent_id === team.default_agent_id);
  const members = <article className="etd-panel">
    <Table<TeamDetail['members'][number]> rowKey="agent_id" dataSource={team.members} pagination={false}
      columns={[
        { title: t('aiTeams.member'), dataIndex: 'name', render: (name: string, member) =>
          <>{name}{member.agent_id === team.default_agent_id && <Tag color="blue">{t('aiTeams.executor')}</Tag>}</> },
        { title: t('aiTeams.role'), dataIndex: 'role' },
        { title: t('aiTeams.responsibility'), dataIndex: 'responsibility' },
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
      <div className="etd-identity"><span className="et-icon"><TeamOutlined/></span>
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
    <Tabs className="etd-tabs" destroyOnHidden items={[
      { key: 'overview', label: t('aiTeams.overview'), icon: <AppstoreOutlined/>, children:
        <article className="etd-panel"><Descriptions column={1} items={[
          { key: 'executor', label: t('aiTeams.executor'), children: executor?.name ?? '—' },
          { key: 'scope', label: t('aiTeams.scope'), children: team.settings.scope || '—' },
          { key: 'channels', label: t('aiTeams.channels'), children: team.settings.channels.join(' · ') || '—' },
          { key: 'sla', label: 'SLA', children: team.settings.sla || '—' },
        ]}/></article> },
      { key: 'members', label: t('aiTeams.members'), icon: <TeamOutlined/>, children: members },
      { key: 'tasks', label: t('aiTeams.tasks'), icon: <ProfileOutlined/>, children: <TeamTasks team={team}/> },
    ]}/>
  </section>;
}
