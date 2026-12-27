import { useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Descriptions, Drawer, Input, Modal, Select, Space, Spin, Table, Tag } from 'antd';
import { useTranslation } from 'react-i18next';
import { dateTime } from '../../i18n';
import {
  commitGovernanceBatch, exportDecisions, governanceCapabilities, governanceDecisionPage, previewGovernanceBatch,
  type BatchPreview, type DecisionMetadata, type DecisionPage, type GovernanceCapabilities,
} from '../../shared/api/authorizationGovernance';

interface PendingBatch {
  preview: BatchPreview;
  body: unknown;
  replay: string;
}

export function GovernancePanel({ decisionWorkspace }: { decisionWorkspace?: string } = {}) {
  const { t } = useTranslation();
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [capabilities, setCapabilities] = useState<GovernanceCapabilities>();
  useEffect(() => {
    setFailed(false);
    setCapabilities(undefined);
    const controller = new AbortController();
    void governanceCapabilities(controller.signal, decisionWorkspace)
      .then(value => { if (!controller.signal.aborted) setCapabilities(value); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [decisionWorkspace, retry]);
  if (decisionWorkspace && failed) return <Alert type="error" showIcon title={t('governance.failed')}
    action={<Button onClick={() => setRetry(n => n + 1)}>{t('重试')}</Button>} />;
  if (decisionWorkspace && !capabilities) return <Spin />;
  if (decisionWorkspace && capabilities &&
    ((!capabilities.read && !capabilities.export) || capabilities.workspace_id !== decisionWorkspace)) {
    return <Alert type="warning" showIcon title={t('permission.unavailable')} />;
  }

  return capabilities
    ? <WorkspaceGovernance key={capabilities.workspace_id} capabilities={capabilities} decisionsOnly={!!decisionWorkspace} />
    : null;
}

interface WorkspaceGovernanceProps {
  capabilities: GovernanceCapabilities;
  decisionsOnly: boolean;
}

function WorkspaceGovernance({ capabilities, decisionsOnly }: WorkspaceGovernanceProps) {
  const { t } = useTranslation();
  const [correlation, setCorrelation] = useState('');
  const [page, setPage] = useState<DecisionPage>();
  const [detail, setDetail] = useState<DecisionMetadata>();
  const [history, setHistory] = useState<(string | null)[]>([null]);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const [store, setStore] = useState<'grants' | 'knowledge'>('grants');
  const [source, setSource] = useState('');
  const [pending, setPending] = useState<PendingBatch>();
  const [confirming, setConfirming] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<'invalid' | 'failed' | 'stale'>();
  const [committed, setCommitted] = useState<{ revision: number; changed: number }>();
  const workspace = capabilities.workspace_id;

  async function run(task: () => Promise<void>) {
    setWorking(true);
    setError(undefined);
    try {
      await task();
    } catch (failure) {
      const stale = failure instanceof Error && failure.message.includes('BATCH_PREVIEW_STALE');
      if (stale) {
        setPending(undefined);
        setConfirming(false);
      }
      setError(stale ? 'stale' : 'failed');
    } finally {
      setWorking(false);
    }
  }

  async function load(next: (string | null)[]) {
    await run(async () => {
      const controller = new AbortController();
      request.current = controller;
      const data = await governanceDecisionPage(workspace, next.at(-1) ?? null, correlation.trim(), false, controller.signal);
      if (controller.signal.aborted) return;
      setPage(data);
      setHistory(next);
    });
  }

  async function exportPage() {
    await run(async () => {
      const controller = new AbortController();
      request.current = controller;
      const items = await exportDecisions(workspace, correlation.trim(), controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(new Blob([JSON.stringify(items, null, 2)], {
        type: 'application/json',
      }));
      const link = document.createElement('a');
      link.href = url;
      link.download = 'authorization-decisions.json';
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }

  function resetBatch() {
    setPending(undefined);
    setCommitted(undefined);
    setError(undefined);
  }

  async function preview() {
    resetBatch();
    let body: unknown;
    try {
      body = JSON.parse(source);
    } catch {
      setError('invalid');
      return;
    }
    await run(async () => {
      const result = await previewGovernanceBatch(workspace, store, body);
      setPending({ preview: result, body, replay: crypto.randomUUID() });
    });
  }

  async function commit() {
    if (!pending || !capabilities.commit) return;
    await run(async () => {
      const result = await commitGovernanceBatch(
        workspace, store, pending.preview.id, pending.replay, pending.body,
      );
      setCommitted({ revision: result.revision, changed: result.changed.filter(Boolean).length });
      setPending(undefined);
      setSource('');
      setConfirming(false);
    });
  }

  return (
    <Card title={t('governance.title')} extra={t('governance.workspace {{workspace}}', { workspace })}>
      <Space orientation="vertical" size="large" style={{ width: '100%' }}>
        {error && <Alert type="error" showIcon title={t('governance.' + error)} />}
        {(capabilities.read || capabilities.export) && <section>
          <h2>{t('governance.decisions')}</h2>
          <Space wrap>
            <Input
              allowClear disabled={working} aria-label={t('governance.correlation')}
              placeholder={t('governance.correlation')} value={correlation} onChange={event => {
                setCorrelation(event.target.value);
                setPage(undefined);
                setHistory([null]);
                setError(undefined);
              }}
            />
            {capabilities.read && <Button loading={working} onClick={() => void load([null])}>
              {t('governance.search')}
            </Button>}
            {capabilities.export && <Button disabled={working} onClick={() => void exportPage()}>
              {t('governance.download')}
            </Button>}
          </Space>
          {page && <>
            <Table
              size="small" pagination={false} loading={working} rowKey="index"
              dataSource={page.items.map((item, index) => ({ ...item, index }))} scroll={{ x: 980 }}
              columns={[
                { title: t('governance.time'), dataIndex: 'created_at', render: dateTime },
                { title: t('governance.type'), dataIndex: 'resource_type' },
                { title: t('governance.action'), dataIndex: 'action' },
                { title: t('governance.result'), dataIndex: 'decision',
                  render: value => value ? <Tag color={value.toLowerCase() === 'deny' ? 'red' : 'blue'}>{value}</Tag> : '—' },
                { title: t('governance.reason'), dataIndex: 'reason_code' },
                { title: t('governance.policy'), dataIndex: 'policy_version' },
                { title: t('governance.correlation'), dataIndex: 'correlation_id', ellipsis: true },
                { title: t('permission.detail'), render: (_, record) => <Button type="link"
                  onClick={() => setDetail(record)}>{t('permission.detail')}</Button> },
              ]}
            />
            <Space>
              {history.length > 1 && <Button disabled={working} onClick={() => void load(history.slice(0, -1))}>
                {t('workspaceAuthorization.previous')}
              </Button>}
              {page.cursor && <Button disabled={working} onClick={() => void load([...history, page.cursor])}>
                {t('governance.next')}
              </Button>}
            </Space>
            <Drawer title={t('governance.decisions')} open={!!detail} onClose={() => setDetail(undefined)}>
              {detail && <Descriptions bordered column={1} items={Object.entries({
                time: dateTime(detail.created_at), correlation: detail.correlation_id, type: detail.resource_type,
                action: detail.action, result: detail.decision, reason: detail.reason_code, policy: detail.policy_version,
              }).map(([key, value]) => ({key, label: t('governance.' + key), children: value || '—'}))} />}
            </Drawer>
          </>}
        </section>}
        {!decisionsOnly && capabilities.preview && <section>
          <h2>{t('governance.batch')}</h2>
          <Space orientation="vertical" style={{ width: '100%' }}>
            <Select disabled={working} aria-label={t('governance.store')} value={store}
              onChange={value => { setStore(value); resetBatch(); }}
              options={[
                { value: 'grants', label: t('governance.grants') },
                { value: 'knowledge', label: t('governance.knowledge') },
              ]}
            />
            <Input.TextArea disabled={working} value={source} rows={5} maxLength={65536}
              aria-label={t('governance.operations')} placeholder={t('governance.operations')}
              onChange={event => { setSource(event.target.value); resetBatch(); }}
            />
            <Space wrap>
              <Button disabled={working || !source.trim()} onClick={() => void preview()}>
                {t('governance.preview')}
              </Button>
              {capabilities.commit && <Button type="primary" disabled={working || !pending}
                onClick={() => setConfirming(true)}>
                {t('governance.commit')}
              </Button>}
            </Space>
            {pending && <Descriptions column={2} size="small" items={[
              { key: 'create', label: t('governance.creates'), children: pending.preview.creates },
              { key: 'revoke', label: t('governance.revokes'), children: pending.preview.revokes },
              { key: 'revision', label: t('governance.revision'), children: pending.preview.revision },
              { key: 'expires', label: t('governance.expires'), children: dateTime(pending.preview.expires_at) },
            ]} />}
            {committed !== undefined && <Alert type="success"
              title={t('governance.committed {{revision}} {{changed}}', committed)} />}
          </Space>
        </section>}
      </Space>
      <Modal open={confirming} title={t('governance.commit')} confirmLoading={working}
        onOk={() => void commit()} onCancel={() => { if (!working) setConfirming(false); }}
        okText={t('governance.commit')} cancelText={t('common.cancel')}>
        {t('governance.confirm {{create}} {{revoke}} {{workspace}}', {
          create: pending?.preview.creates ?? 0, revoke: pending?.preview.revokes ?? 0, workspace,
        })}
        {error && <Alert type="error" title={t('governance.' + error)} />}
      </Modal>
    </Card>
  );
}
