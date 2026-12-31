import { useState } from 'react';
import { Alert, Button, Checkbox, Input, InputNumber, Modal, Select, Space, Tag } from 'antd';
import { api, post } from '../../../shared/api/client';
import { currentWorkspace } from '../../../shared/api/consoleScope';
import { DiagnosticTimeline } from '../../../shared/components/ExecutionSteps';
import { t, errorText } from '../../../i18n';

interface Snapshot {
  version: number | null;
  digest: string;
  scenarios: Record<string, string>;
}
interface Result extends Snapshot {
  simulation_id: string;
  scenario: string;
  steps_url: string;
  status: string;
  mode: string;
  effects: string[];
  response: string | null;
  reason: string | null;
}

export function PublishedRehearsal({ permissions }: { permissions: readonly string[] }) {
  const [app, setApp] = useState('');
  const [version, setVersion] = useState<number | null>(1);
  const canRun = permissions.includes('application.simulation.run');
  const canRead = permissions.includes('application.simulation.read');
  if ((!canRun && !canRead) || permissions.includes('application.run')) return null;
  return <section className="ui-card-surface ep-panel">
    <h2 className="ep-panel-title">{t('simulation.title')}</h2>
    <Space wrap>
      <Input value={app} onChange={event => setApp(event.target.value.trim())}
        aria-label={t('应用标识')} placeholder={t('应用标识')} />
      <InputNumber value={version} onChange={setVersion} min={1} max={2147483647}
        precision={0} aria-label={t('发布版本')} prefix="v" />
      <Simulation key={JSON.stringify([app, version, canRun, canRead])} app={app}
        version={version} disabled={!version || !/^[a-z0-9-]+$/.test(app)}
        scriptedOnly canRun={canRun} canRead={canRead}/>
    </Space>
  </section>;
}

export function Simulation({
  app,
  version,
  disabled,
  onOpen,
  scriptedOnly = false,
  canRun = true,
  canRead = true,
}: {
  app: string;
  version: number | null;
  disabled: boolean;
  onOpen?: () => void;
  scriptedOnly?: boolean;
  canRun?: boolean;
  canRead?: boolean;
}) {
  const path = '/service-apps/' + encodeURIComponent(app) + '/simulations';
  const workspace = currentWorkspace();
  const [open, setOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<Snapshot>();
  const [scenario, select] = useState('');
  const [gateway, setGateway] = useState(false);
  const [result, setResult] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [historyId, setHistoryId] = useState('');
  const [history, setHistory] = useState<Snapshot & { mode: string; scenario: string; path: string }>();
  async function replay() {
    const url = path + '/' + historyId + '/steps';
    setBusy(true);
    setHistory(undefined);
    setError('');
    try {
      const saved = await api<Snapshot & { mode: string; scenario: string }>(url + '?limit=1', {
        cache: 'no-store',
      });
      if (workspace === currentWorkspace()) setHistory({ ...saved, path: url });
    } catch (e) {
      setError(errorText(e instanceof Error ? e.message : String(e)));
    } finally {
      setBusy(false);
    }
  }
  const [error, setError] = useState('');

  async function prepare() {
    onOpen?.();
    setOpen(true);
    setHistory(undefined);
    setGateway(false);
    setSnapshot(undefined);
    setResult(undefined);
    setBusy(true);
    setError('');
    try {
      const meta = await api<Snapshot>(path + '/snapshot' + (version ? '?version=' + version : ''), {
        cache: 'no-store',
      });
      if (workspace !== currentWorkspace()) return;
      setSnapshot(meta);
      select(Object.keys(meta.scenarios)[0] || '');
    } catch (e) {
      setError(errorText(e instanceof Error ? e.message : String(e)));
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    if (!snapshot || workspace !== currentWorkspace()) return;
    setBusy(true);
    setResult(undefined);
    setError('');
    try {
      const data = await post<Result>(path, {
        version,
        digest: snapshot.digest,
        scenario,
        mode: gateway ? 'gateway' : 'scripted',
        consent: gateway,
      });
      if (workspace === currentWorkspace()) setResult(data);
    } catch (e) {
      setError(errorText(e instanceof Error ? e.message : String(e)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button disabled={disabled || busy} onClick={prepare}>
        {t('simulation.title')}
      </Button>
      <Modal
        width={760}
        open={open}
        onCancel={() => {
          setOpen(false);
          setGateway(false);
          setHistoryId('');
          setHistory(undefined);
          setResult(undefined);
          setError('');
        }}
        title={t('simulation.title')}
        footer={canRun &&
          <Button
            type="primary"
            loading={busy}
            disabled={!snapshot || !scenario || disabled}
            onClick={submit}
          >
            {t('simulation.run')}
          </Button>
        }
      >
        <Space orientation="vertical" style={{ width: '100%' }}>
          <Alert showIcon type="info" title={t('simulation.info')} />
          {error && <Alert type="error" title={error} />}
          {snapshot && (
            <>
              <code style={{ overflowWrap: 'anywhere' }}>
                {app} · {version ? 'v' + version : t('simulation.draft')} · {snapshot.digest}
              </code>
              {scenario ? (
                <Select
                  style={{ width: '100%' }}
                  value={scenario}
                  disabled={busy}
                  onChange={(v) => {
                    select(v);
                    setGateway(false);
                    setError('');
                    setResult(undefined);
                  }}
                  options={Object.entries(snapshot.scenarios).map(([value, key]) => ({
                    value,
                    label: t('simulation.' + value) + ' · ' + key,
                  }))}
                />
              ) : (
                <Alert type="warning" title={t('simulation.empty')} />
              )}
              {!scriptedOnly && <Checkbox
                checked={gateway}
                disabled={busy}
                onChange={(e) => {
                  setGateway(e.target.checked);
                  setError('');
                  setResult(undefined);
                }}
              >
                {t('simulation.consent')}
              </Checkbox>}
            </>
          )}
          {canRead && <Space.Compact style={{ width: '100%' }}>
            <Input
              placeholder={t('simulation.id')}
              aria-label={t('simulation.id')}
              value={historyId}
              disabled={busy}
              onChange={(e) => {
                setHistoryId(e.target.value.trim());
                setHistory(undefined);
              }}
            />
            <Button
              onClick={replay}
              disabled={busy || !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(historyId)}
            >
              {t('simulation.replay')}
            </Button>
          </Space.Compact>}
          {history && (
            <section>
              <strong>
                {t('simulation.replay')} · {t('simulation.' + history.mode)} ·{' '}
                {t('simulation.' + history.scenario)}
              </strong>
              <p style={{ overflowWrap: 'anywhere' }}>
                {history.version ? 'v' + history.version : t('simulation.draft')} · {history.digest}
              </p>
              <DiagnosticTimeline key={history.path} path={history.path} />
            </section>
          )}
          {result && (
            <>
              <Tag>
                {t('simulation.' + result.mode)} · {t('runDetail.step.simulation.' + result.status)}
              </Tag>
              <code>{result.simulation_id}</code>
              {result.reason && <Alert type="warning" title={t('simulation.' + result.reason)} />}
              {result.effects.map((effect) => (
                <Tag key={effect} color="blue">
                  {t('runDetail.step.simulation.' + effect)}
                </Tag>
              ))}
              {result.response && (
                <p>
                  {result.mode === 'scripted' ? t('simulation.answer.' + result.scenario) : result.response}
                </p>
              )}
              {canRead && <DiagnosticTimeline key={result.simulation_id} path={result.steps_url} />}
            </>
          )}
        </Space>
      </Modal>
    </>
  );
}
