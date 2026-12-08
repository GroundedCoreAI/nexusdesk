import { useState } from 'react';
import type { ReactNode } from 'react';
import { Button, Card, Descriptions, Modal, Segmented, Table, Tabs } from 'antd';
import { dateTime, errorText, t } from '../../i18n/index';
import { Alert, Badge, Trace, useResource } from '../../shared/components/ui';

interface Run {
  id: string;
  status: string;
  error_code: string | null;
  created_at: string;
  source: string;
  duration: number | null;
}

interface Activity {
  summary: { total: number; completed: number; failed: number; avg_duration: number | null };
  items: Run[];
}

export function EmployeeActivity({ agentId, kind, children, analysis = false }: {
  agentId: string;
  kind: 'records' | 'evaluation';
  children: ReactNode;
  analysis?: boolean;
}) {
  const [tab, setTab] = useState(kind === 'records' ? 'conversations' : analysis ? 'summary' : 'quality');
  const [days, setDays] = useState(7);
  const [runId, setRunId] = useState<string | null>(null);
  const activity = useResource<Activity>(tab === 'conversations' || tab === 'quality'
    ? null : '/agents/' + encodeURIComponent(agentId) + '/activity?days=' + days);
  const summary = activity.data?.summary;
  const range = <Segmented aria-label={t('employeeDetail.period')} value={days} onChange={setDays}
    options={[{ label: t('employeeDetail.last7'), value: 7 }, { label: t('employeeDetail.last30'), value: 30 }]}/>;
  const records = <Card extra={range} title={t(tab === 'errors' ? 'employeeDetail.errors' : 'employeeDetail.executions')}>
    <Alert error={activity.error}/>
    <Table<Run> rowKey="id" loading={activity.loading} scroll={{ x: 560 }}
      dataSource={activity.data?.items?.filter(run => tab !== 'errors' || run.status === 'failed') ?? []}
      columns={[
        { title: 'Run ID', dataIndex: 'id', render: (id: string) =>
          <Button type="link" onClick={() => setRunId(id)}>{id}</Button> },
        { title: t("来源"), dataIndex: 'source', render: (source: string) => source === 'playground' ? t("试聊") : t("业务") },
        { title: t("状态"), dataIndex: 'status', render: (status: string) => <Badge value={status}/> },
        { title: t("创建时间"), dataIndex: 'created_at', render: (value: string) => dateTime(value) },
        { title: t("平均耗时"), dataIndex: 'duration', render: (value: number | null) => value == null ? '—' : value.toFixed(2) + ' s' },
        ...(tab === 'errors' ? [{ title: t('employeeDetail.errors'), dataIndex: 'error_code', render: (value: string | null) => value ? errorText(value) : '—' }] : []),
      ]}/>
  </Card>;
  return <div className="employee-detail-scroll">
    <Tabs activeKey={tab} onChange={setTab} destroyOnHidden items={kind === 'records' ? [
      { key: 'conversations', label: t("对话记录"), children },
      { key: 'runs', label: t('employeeDetail.executions'), children: records },
      { key: 'errors', label: t('employeeDetail.errors'), children: records },
    ] : [
      { key: 'summary', label: t('employeeDetail.production'), children:
        <Card title={t('employeeDetail.production')} extra={range} loading={activity.loading}>
          <Alert error={activity.error}/>
          <Descriptions items={[
            { key: 'total', label: t('employeeDetail.executions'), children: summary?.total ?? '—' },
            { key: 'success', label: t('enterprise.metric.success'), children: summary && summary.completed + summary.failed ? (summary.completed / (summary.completed + summary.failed) * 100).toFixed(1) + '%' : '—' },
            { key: 'failed', label: t('employeeDetail.errors'), children: summary?.failed ?? '—' },
            { key: 'time', label: t("平均耗时"), children: summary?.avg_duration != null ? summary.avg_duration.toFixed(2) + ' s' : '—' },
          ]}/>
        </Card> },
      { key: 'quality', label: t("评测"), children },
    ]}/>
    <Modal open={!!runId} title={t("运行详情")} footer={null} width={920} onCancel={() => setRunId(null)}>
      {runId && <Trace runId={runId}/>}
    </Modal>
  </div>;
}
