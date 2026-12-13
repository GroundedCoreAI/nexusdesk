import { Alert, Button, Table, Tag } from 'antd';
import { dateTime, t } from '../../i18n';
import { useResource } from '../../shared/components/ui';

interface ExecutionAdapter {
  engine_id: string;
  protocol_id: string;
  adapter_version: string;
  available: boolean;
}

interface ExecutionWorker {
  worker_id: string;
  host: string;
  status: string;
  version: string | null;
  checked_at: string;
  beat_at: string;
  online: boolean;
}

// The probe already classified *why* a worker cannot run the CLI; collapsing
// that to online/offline threw the diagnosis away. Runtime statuses are reported
// by `worker_probe.probe_runtime`, and each one names a different operator
// action: install the CLI, pin the version allowlist, upgrade the binary,
// replace a shell shim, or read the worker log.
const PROBE_STATUS: Record<string, { label: string; color: string }> = {
  cli_verified: { label: 'executionWorkers.status.verified', color: 'success' },
  missing: { label: 'executionWorkers.status.missing', color: 'error' },
  configuration_required: {
    label: 'executionWorkers.status.configurationRequired',
    color: 'warning',
  },
  incompatible: { label: 'executionWorkers.status.incompatible', color: 'error' },
  unsupported_workdir: {
    label: 'executionWorkers.status.unsupportedWorkdir',
    color: 'warning',
  },
  unsupported_launcher: {
    label: 'executionWorkers.status.unsupportedLauncher',
    color: 'warning',
  },
  probe_failed: { label: 'executionWorkers.status.probeFailed', color: 'warning' },
};

function adapterName(adapter: ExecutionAdapter) {
  if (adapter.engine_id === 'react' && adapter.protocol_id === 'native') return t('平台对话');
  if (adapter.engine_id === 'codex' && adapter.protocol_id === 'cli_exec') return t('Codex CLI');
  if (adapter.engine_id === 'codex' && adapter.protocol_id === 'app_server') return 'Codex App Server';
  return adapter.engine_id;
}

function isCodexCli(adapter: ExecutionAdapter) {
  return adapter.engine_id === 'codex' && adapter.protocol_id === 'cli_exec';
}

// One tag per distinct status, with a count when several workers disagree: a
// mixed fleet (one verified, one missing the binary) must not read as healthy.
function probeTags(online: ExecutionWorker[]) {
  const counts = new Map<string, number>();
  for (const worker of online) counts.set(worker.status, (counts.get(worker.status) ?? 0) + 1);
  return [...counts].map(([status, count]) => {
    const meta = PROBE_STATUS[status];
    return <Tag key={status} color={meta?.color ?? 'default'}>
      {meta ? t(meta.label) : status}{count > 1 ? ` ×${count}` : ''}
    </Tag>;
  });
}

function Diagnosis({ workers }: { workers: ExecutionWorker[] | null }) {
  if (workers === null) return <>—</>;
  // No worker has ever reported for this tenant: the embedded worker may not be
  // running, or the probe table was never written — different from "reported,
  // but stale", which the offline tag covers.
  if (workers.length === 0) return <Tag color="default">{t('executionWorkers.noReports')}</Tag>;
  const online = workers.filter(worker => worker.online);
  const versions = [...new Set(online.map(worker => worker.version).filter(Boolean))];
  return <div className="ss-diagnosis">
    <div className="ss-diagnosis-line">
      <Tag color={online.length ? 'success' : 'default'}>
        {t(online.length ? 'executionWorkers.online' : 'executionWorkers.offline')}
      </Tag>
      {probeTags(online)}
    </div>
    {versions.length > 0 && <div className="ss-diagnosis-note">{versions.join(' / ')}</div>}
  </div>;
}

export function ExecutionAdaptersPanel() {
  const { data, error, loading, refresh } = useResource<ExecutionAdapter[]>('/agents/execution-adapters');
  const workers = useResource<ExecutionWorker[]>('/agents/execution-workers', 15000);

  return <div className="ss-form">
    <section className="ss-card">
      <header className="ss-card-heading"><h2>{t('employeeDetail.engine')}</h2></header>
      {error ? <Alert type="error" showIcon message={error}
        action={<Button size="small" onClick={refresh}>{t('重试')}</Button>} />
        : <Table<ExecutionAdapter>
          rowKey={row => [row.engine_id, row.protocol_id, row.adapter_version].join('/')}
          dataSource={data ?? []}
          loading={loading || data === null}
          pagination={false}
          scroll={{ x: 680 }}
          expandable={{
            rowExpandable: row => isCodexCli(row) && (workers.data?.length ?? 0) > 0,
            expandedRowRender: () => <Table<ExecutionWorker>
              rowKey={worker => worker.worker_id}
              dataSource={workers.data ?? []}
              pagination={false}
              size="small"
              columns={[
                { title: t('executionWorkers.host'), dataIndex: 'host' },
                {
                  title: t('executionWorkers.probe'),
                  key: 'status',
                  render: (_, worker) => {
                    const meta = PROBE_STATUS[worker.status];
                    return <Tag color={meta?.color ?? 'default'}>
                      {meta ? t(meta.label) : worker.status}
                    </Tag>;
                  },
                },
                {
                  title: t('executionWorkers.cliVersion'),
                  key: 'version',
                  render: (_, worker) => worker.version ?? '—',
                },
                {
                  title: t('executionWorkers.checkedAt'),
                  key: 'checked_at',
                  render: (_, worker) => worker.checked_at ? dateTime(worker.checked_at) : '—',
                },
              ]}
            />,
          }}
          columns={[
            { title: t('适配器'), key: 'adapter', render: (_, row) => adapterName(row) },
            { title: t('协议'), dataIndex: 'protocol_id' },
            { title: t('版本'), dataIndex: 'adapter_version' },
            {
              title: t('状态'),
              key: 'availability',
              render: (_, row) => <Tag color={row.available ? 'success' : 'default'}>
                {t(row.available ? '可用' : '不可用')}
              </Tag>,
            },
            {
              title: t('executionWorkers.diagnosis'),
              key: 'diagnosis',
              render: (_, row) => isCodexCli(row)
                ? <Diagnosis workers={workers.data} />
                : '—',
            },
          ]}
        />}
    </section>
  </div>;
}
