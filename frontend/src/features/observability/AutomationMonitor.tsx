import { Button, Card, Descriptions, Space, Statistic, Table } from 'antd';
import { t } from '../../i18n/index';
import { Alert, time, useResource } from '../../shared/components/ui';

interface Monitor {
    automation: boolean;
    events_enabled: boolean;
    embedded: boolean;
    poll_seconds: number;
    enabled: number;
    due: number;
    pending: number;
    awaiting: number;
    failures: number;
    executors: { id: string; name: string; published_version: number | null; allowed_version: number }[];
    events: { id: number; action: string; created_at: string }[];
}

export function AutomationMonitor() {
    const { data, error, refresh } = useResource<Monitor>('/task-plans/monitor', 30000);
    const toggle = (on: boolean) => on ? t('automation.on') : t('automation.off');
    return <Card title={t('automation.title')} extra={<Button onClick={refresh}>{t('刷新')}</Button>}>
        <Alert error={error}/>
        {data && !error && <Space orientation="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions bordered column={{ xs: 1, md: 2 }} items={[
                { key: 'active', label: t('automation.switch'), children: toggle(data.automation) },
                { key: 'events', label: t('automation.events'), children: toggle(data.events_enabled) },
                { key: 'mode', label: t('automation.mode'), children: data.embedded ? t('automation.embedded') : t('automation.worker') },
                { key: 'poll', label: t('automation.poll'), children: data.poll_seconds },
            ]}/>
            <Space wrap size="large">
                <Statistic title={t('automation.enabled')} value={data.enabled}/>
                <Statistic title={t('automation.due')} value={data.due}/>
                <Statistic title={t('automation.pending')} value={data.pending}/>
                <Statistic title={t('automation.awaiting')} value={data.awaiting}/>
                <Statistic title={t('automation.failures')} value={data.failures}/>
            </Space>
            <Table rowKey="id" size="small" dataSource={data.executors} columns={[
                { title: t('automation.executor'), dataIndex: 'name' },
                { title: t('automation.allowed'), dataIndex: 'allowed_version' },
                { title: t('automation.published'), dataIndex: 'published_version' },
            ]}/>
            <Table rowKey="id" size="small" dataSource={data.events} columns={[
                { title: t('automation.audit'), dataIndex: 'action' },
                { title: t('创建时间'), dataIndex: 'created_at', render: (value: string) => time(value) },
            ]}/>
        </Space>}
    </Card>;
}
