import { useCustomerActions } from '../authorization-governance/useCustomerActions';
import { SearchField } from '../../shared/components/SearchField';
import { StatusLabel } from '../../shared/components/StatusLabel';
import { t, errorText } from '../../i18n/index';
import { MenuVisibility } from '../../app/menuAccess';
import { useContext, useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Select, Timeline, Tag, Checkbox, Descriptions, Drawer, Empty, Form, Input, Tabs, Space, Table, Typography, App } from 'antd';
import { ReloadOutlined, FileTextOutlined, ClockCircleOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { api, type Ticket } from '../../shared/api/client';
import { useAccess, time, useResource } from '../../shared/components/ui';
const labels = (): Record<string, string> => ({ open: t("待处理"), in_progress: t("处理中"), waiting_customer: t("待客户补充"), resolved: t("已解决"), closed: t("已关闭") });
const transitions: Record<string, string[]> = { open: ['in_progress', 'closed'], in_progress: ['waiting_customer', 'resolved', 'closed'], waiting_customer: ['in_progress', 'closed'], resolved: ['in_progress', 'closed'], closed: [] };
const verbs = (): Record<string, string> => ({ in_progress: t("开始处理"), waiting_customer: t("等待客户补充"), resolved: t("解决工单"), closed: t("关闭工单") });
export function TicketsPage() {
    const visible = useContext(MenuVisibility);
    const params = new URLSearchParams(location.hash.split('?')[1]);
    const cid = params.get('cid');
    const tid = params.get('tid');
    const focused = useRef(false);
    const [filter, setFilter] = useState<string | undefined>(params.get('status') === 'open' ? 'open' : undefined);
    const rows = useResource<Ticket[]>(tid ? `/tickets?tid=${encodeURIComponent(tid)}`
      : cid ? `/tickets?cid=${encodeURIComponent(cid)}` : params.get('status') === 'open' && filter === 'open' ? '/tickets?open_only=true' : '/tickets');
    const { canManageTicket: operator, mutate } = useCustomerActions();
    const admin = useAccess().permissions.includes('platform.admin');
    const { message } = App.useApp();
    const [selected, setSelected] = useState<Ticket | null>(null);
    useEffect(() => {
        const latest = rows.data?.find(row => row.id === selected?.id);
        if (latest && latest.revision === selected?.revision && latest !== selected) setSelected(latest);
    }, [rows.data, selected]);
    const [query, setQuery] = useState('');
    const [page, setPage] = useState(1);
    const [note, setNote] = useState('');
    const [isCommitment, setIsCommitment] = useState(false);
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    const filtered = (rows.data || []).filter(t => (!filter || t.status === filter) && `${t.ticket_no || t.id} ${t.title}`.toLowerCase().includes(query.toLowerCase()));
    const counts = (rows.data ?? []).reduce<Record<string, number>>((summary, ticket) => {
        summary[ticket.status] = (summary[ticket.status] ?? 0) + 1;
        return summary;
    }, {});
    const summaries = [
        { key: undefined, label: t("全部工单"), value: rows.data?.length, icon: <FileTextOutlined /> },
        { key: 'open', label: labels().open, value: counts.open, icon: <ClockCircleOutlined /> },
        { key: 'in_progress', label: labels().in_progress, value: counts.in_progress, icon: <ClockCircleOutlined /> },
        { key: 'resolved', label: labels().resolved, value: counts.resolved, icon: <CheckCircleOutlined /> },
    ];
    const staff = useResource<{id:string;name:string;enabled:boolean;role:string}[]>(
      admin && selected ? '/staff' : null);
    const [assignee, setAssignee] = useState<string | null>();
    const [deadline, setDeadline] = useState<string>();
    function open(ticket: Ticket) { setSelected(ticket); setAssignee(undefined); setDeadline(undefined); setNote(''); setIsCommitment(false); setError(''); }
    useEffect(() => {
        if (!tid || focused.current) return;
        const ticket = rows.data?.find(row => row.id === tid);
        if (ticket) { focused.current = true; open(ticket); }
    }, [rows.data, tid]);
    async function reloadSelected() {
        if (!selected || busy)
            return;
        setBusy(true);
        try {
            const latest = await api<Ticket[]>(`/tickets?tid=${encodeURIComponent(selected.id)}`);
            const found = latest.find(t => t.id === selected.id);
            if (found) {
                open(found);
                setError('');
                rows.refresh();
            }
            else
                setError(t("当前工单已不在最近记录中，请重新查询"));
        }
        catch (e) {
            setError(e instanceof Error ? e.message : t("刷新失败"));
        }
        finally {
            setBusy(false);
        }
    }
    async function update(status: string, scheduling = false) {
        if (!selected || busy)
            return;
        if (!scheduling && (status === 'closed' || status === 'resolved' || status === selected.status) && !note.trim()) {
            setError(t("请填写处理说明后再提交"));
            return;
        }
        setBusy(true);
        setError('');
        try {
            const saved = await mutate<Ticket>(`/tickets/${selected.id}`, { status, revision: selected.revision,
              ...(scheduling ? {assignee_id: assignee, due_at: deadline === undefined ? undefined :
                  deadline ? new Date(deadline).toISOString() : null} :
                {note: note.trim(), is_commitment: isCommitment && Boolean(note.trim())})
            }, 'PATCH');
            setSelected({ ...selected, ...saved });
            if (scheduling) {
                setAssignee(undefined);
                setDeadline(undefined);
                rows.refresh();
                message.success(t('工单已更新'));
                return;
            }
            setNote('');
            setIsCommitment(false);
            rows.refresh();
            void message.success(t("工单已更新"));
        }
        catch (e) {
            setError(e instanceof Error ? e.message : t("更新失败，请重试"));
        }
        finally {
            setBusy(false);
        }
    }
    return <>
      {(cid || tid || params.has('status')) && <Button href="#/tickets">{t('全部工单')}</Button>}
    {rows.error && <Alert type="error" showIcon title={t("工单加载失败")} description={errorText(rows.error)} action={<Button onClick={rows.refresh}>{t("重试")}</Button>}/>}
    <div className="workspace-summary">
      {summaries.map(({ key, label, value, icon }) => <button key={label} type="button" className="workspace-summary-item workspace-choice ui-card-metric ui-card-interactive"
        aria-pressed={filter === key} onClick={() => { setFilter(key); setPage(1); }}>
        <span className="workspace-summary-icon" aria-hidden>{icon}</span>
        <span><strong>{rows.data ? value ?? 0 : '—'}</strong><small>{label}</small></span>
      </button>)}
    </div>
    <Card className="ticket-workspace workspace-surface">
      <Tabs activeKey={filter || 'all'} onChange={key => { setFilter(key === 'all' ? undefined : key); setPage(1); }} items={[{ key: 'all', label: t("全部工单") }, ...Object.entries(labels()).map(([key, label]) => ({ key, label }))]}/>
      <div className="ticket-toolbar workspace-controls ui-filterbar"><SearchField className="ticket-search"  aria-label={t("搜索工单")} placeholder={t("搜索工单编号或标题")} allowClear value={query} onChange={e => { setQuery(e.target.value); setPage(1); }}/><Typography.Text type="secondary">{t("仅筛选最近 100 条工单")}</Typography.Text><Button icon={<ReloadOutlined />} onClick={rows.refresh} loading={rows.loading}>{t("刷新")}</Button></div>
      <Table<Ticket> rowKey="id" dataSource={filtered} loading={rows.loading} scroll={{ x: 850 }} pagination={{ current: page, onChange: setPage, pageSize: 10, showSizeChanger: false, showTotal: total => t("本次加载 {{v0}} 条", { v0: total }) }} locale={{ emptyText: <Empty description={query || filter ? t("没有符合条件的工单") : t("在会话中拟定并确认后，工单会出现在这里")}/> }} columns={[
            { title: t("工单"), key: 'ticket', width: 320, render: (_, t) => <><Button type="link" onClick={() => open(t)}>{t.title}</Button><div><Typography.Text type="secondary" code>{t.ticket_no || t.id}</Typography.Text></div></> },
            { title: t("状态"), dataIndex: 'status', render: (s: string) => <StatusLabel status={s}>{labels()[s] || s}</StatusLabel> },
            { title: t("优先级"), dataIndex: 'priority', render: (p?: number) => ['—', t("低"), t("普通"), t("高"), t("紧急")][p || 0] },
            { title: t("负责人"), render: (_,row) => row.assignee_name || row.assignee_id?.slice(0,8) || t('未分配') },
            { title: t('响应期限'), render: (_,row) => {
              if (!row.due_at) return '—';
              const remaining = Date.parse(row.due_at) - Date.now();
              return <>{time(row.due_at)} {remaining < 3600000 && !['closed','resolved'].includes(row.status) &&
                <Tag color={remaining < 0 ? 'red' : 'orange'}>{remaining < 0 ? t('已超时') : t('一小时内到期')}</Tag>}</>;
            } },
            { title: t("更新时间"), dataIndex: 'updated_at', render: (value?: string) => value ? time(value) : '—' },
        ]}/>
    </Card>
    <Drawer className="ticket-drawer" title={t("工单详情")} open={Boolean(selected)} size={600} onClose={() => { if (!busy)
        setSelected(null); }} maskClosable={!busy} keyboard={!busy} footer={selected && operator && selected.status !== 'closed' ? <div className="ticket-actions"><Button disabled={busy} onClick={() => void update(selected.status)}>{t("保存备注")}</Button>{transitions[selected.status]?.map(status => <Button key={status} type={status === (selected.status === 'in_progress' ? 'resolved' : 'in_progress') ? 'primary' : 'default'} danger={status === 'closed'} disabled={busy} onClick={() => void update(status)}>{verbs()[status]}</Button>)}</div> : null}>
      {selected && <Space orientation="vertical" size="large" style={{ width: '100%' }}>
        <div className="workspace-record-heading"><Typography.Title level={4}>{selected.title}</Typography.Title><StatusLabel status={selected.status}>{labels()[selected.status] || selected.status}</StatusLabel></div>
        <Space wrap>
          {selected.conversation_id && visible('conversations') && <Button href={`#/conversations/_all?focus=${selected.conversation_id}`}>{t('查看会话')}</Button>}
          {selected.channel && <span>{t('渠道')} {selected.channel}</span>}
          {selected.application_id && <span>{t('服务应用')} {selected.application_id.slice(0, 8)} · v{selected.application_version}</span>}
        </Space>
        {operator && selected.status !== 'closed' && <Space wrap>
          {admin && <Select allowClear aria-label={t('负责人')} style={{minWidth:145}} placeholder={t('未分配')}
            value={assignee === undefined ? selected.assignee_id : assignee}
            onChange={value => setAssignee(value ?? null)}
            options={(Array.isArray(staff.data) ? staff.data : []).filter(s => s.enabled && s.role === 'operator')
              .map(s => ({value:s.id,label:s.name}))}/>}
          <label>{t('响应期限')}<Input type="datetime-local" value={deadline ?? (selected.due_at ?
            new Date(Date.parse(selected.due_at) - new Date(selected.due_at).getTimezoneOffset()*60000).toISOString().slice(0,16) : '')}
            onChange={e => setDeadline(e.target.value)}/></label>
          <Button loading={busy} disabled={deadline === undefined && assignee === undefined}
            onClick={() => void update(selected.status,true)}>{t('保存分配与期限')}</Button>
        </Space>}
        <Descriptions column={1} size="small" items={[{ key: 'id', label: t("工单编号"), children: selected.ticket_no || selected.id }, { key: 'updated', label: t("最近更新"), children: selected.updated_at ? time(selected.updated_at) : '—' }]}/>
        <section className="ticket-detail-section workspace-detail-block"><h3>{t("问题描述")}</h3><p className="ticket-description">{selected.description}</p></section>
        {selected.customer_id && <section className="ticket-detail-section workspace-detail-block"><h3>{t("客户记忆")}</h3>{selected.customer_active === false ? <Typography.Text type="secondary">{t("客户已删除")}</Typography.Text> : <Button type="link" href={`#/memory/customers/${selected.customer_id}`}>{t("查看客户记忆")}</Button>}</section>}
        <section className="ticket-detail-section workspace-detail-block"><h3>{t("最近处理信息")}</h3><p className="ticket-description">{selected.note || t("暂无处理备注")}</p>{selected.resolution && <><h4>{t("解决说明")}</h4><p className="ticket-description">{selected.resolution}</p></>}</section>
        {selected.timeline?.length ? <section><h3>{t('处理时间线')}</h3>
          <Timeline items={selected.timeline.map(event => ({
            content: <div>{time(event.created_at)} · {event.actor_id}
              <div>{event.action_type === 'assigned' ? t('负责人') + ' · ' + (event.new_assignee_id || t('未分配')) :
                (event.new_status && labels()[event.new_status]) || (event.action_type === 'created' ? t('创建工单') : t('处理说明'))} {event.content}</div></div>
          }))}/></section> : null}
        {error && <Alert type="error" showIcon title={t("提交未完成")} description={errorText(error)} action={<Button loading={busy} onClick={() => void reloadSelected()}>{t("加载最新版本")}</Button>}/>}
        {!operator ? <Alert type="info" title={t("当前为只读角色")}/> : selected.status === 'closed' ? <Alert type="success" title={t("工单已关闭，详情只读")}/> : <Form layout="vertical"><Form.Item label={t("处理说明")} required><Input.TextArea aria-label={t("处理说明")} rows={5} maxLength={8000} showCount value={note} onChange={e => setNote(e.target.value)} disabled={busy} placeholder={t("记录本次处理；解决或关闭时必须填写说明")}/></Form.Item><Form.Item label={null}><Checkbox checked={isCommitment} disabled={busy || !note.trim()} onChange={e => setIsCommitment(e.target.checked)}>{t("标记为承诺")}</Checkbox></Form.Item></Form>}
      </Space>}
    </Drawer>
  </>;
}
