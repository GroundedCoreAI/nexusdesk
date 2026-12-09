import { useState } from 'react';
import type { ReactNode } from 'react';
import { Card, Descriptions, Segmented, Tabs } from 'antd';
import { t } from '../../i18n/index';
import { Alert, useResource } from '../../shared/components/ui';

interface Activity {
  summary: { total: number; completed: number; failed: number; avg_duration: number | null };
  total: number;
  items: unknown[];
}

export function EmployeeActivity({ agentId, kind, children, analysis = false }: {
  agentId: string;
  kind: 'records' | 'evaluation';
  children: ReactNode;
  analysis?: boolean;
}) {
  const [tab, setTab] = useState(analysis ? 'summary' : 'quality');
  const [days, setDays] = useState(7);
  // Only the production summary reads this endpoint now: the conversation
  // list owns its own runs, so the records view no longer needs a second
  // run-level query with a separate time window and paging.
  const overview = useResource<Activity>(kind === 'evaluation' && tab === 'summary'
    ? '/agents/' + encodeURIComponent(agentId) + '/activity?days=' + days + '&page=1&page_size=1' : null);
  const summary = overview.data?.summary;
  const range = <Segmented aria-label={t('employeeDetail.period')} value={days} onChange={setDays}
    options={[{ label: t('employeeDetail.last7'), value: 7 }, { label: t('employeeDetail.last30'), value: 30 }]}/>;
  return <div className="employee-detail-scroll">
    {kind === 'records' ? children : <Tabs activeKey={tab} onChange={setTab} destroyOnHidden items={[
      { key: 'summary', label: t('employeeDetail.production'), children:
        <Card title={t('employeeDetail.production')} extra={range} loading={overview.loading}>
          <Alert error={overview.error}/>
          <Descriptions items={[
            { key: 'total', label: t('employeeDetail.executions'), children: summary?.total ?? '—' },
            { key: 'success', label: t('enterprise.metric.success'), children: summary && summary.completed + summary.failed ? (summary.completed / (summary.completed + summary.failed) * 100).toFixed(1) + '%' : '—' },
            { key: 'failed', label: t('employeeDetail.errors'), children: summary?.failed ?? '—' },
            { key: 'time', label: t("平均耗时"), children: summary?.avg_duration != null ? summary.avg_duration.toFixed(2) + ' s' : '—' },
          ]}/>
        </Card> },
      { key: 'quality', label: t("评测"), children },
    ]}/>}
  </div>;
}
