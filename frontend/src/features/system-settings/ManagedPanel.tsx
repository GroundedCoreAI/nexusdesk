import { useEffect, useState } from 'react';
import { App, Button, Drawer, Input, InputNumber, Popconfirm, Spin, Tag } from 'antd';
import { api } from '../../shared/api/client';
import { t } from '../../i18n';
import type { Snapshot } from './settings';

type Values = Record<string, number>;
type Revision = { version: number; created_at: string; actor: string; overrides: Record<string, unknown> };
const path = (group: string) => '/system/settings/' + group;
const title = (key: string) => t('managed.' + key);

export function Revisions({ group, version, refresh }: {
  group: string; version: number; refresh: () => void;
}) {
  const { message } = App.useApp();
  const [rows, setRows] = useState<Revision[]>();
  async function show() {
    try { setRows(await api<Revision[]>(path(group) + '/revisions')); }
    catch { void message.error(title('error')); }
  }
  async function restore(target: number) {
    try {
      await api(path(group) + '/rollback', { method: 'POST', body: JSON.stringify({ version, target }) });
      setRows(undefined);
      refresh();
      void message.success(title('saved'));
    } catch { void message.error(title('error')); }
  }
  return <>
    <Button onClick={show}>{title('history')} · v{version}</Button>
    <Drawer title={title('history')} open={!!rows} onClose={() => setRows(undefined)}>
      {rows?.length === 0 && title('empty')}
      {rows?.map(row => <section className="ss-revision" key={row.version}>
        <strong>v{row.version} · {row.actor}</strong>
        <p>{new Date(row.created_at).toLocaleString()}</p>
        {Object.entries(row.overrides).map(([key, value]) =>
          <p key={key}>{group === 'general' ? t('systemSettings.' + ({showVersion:'version',assistant:'enableAssistant',assistantAgentId:'binding'}[key] ?? key)) : title(key)} · {String(value)}</p>)}
        {row.version !== version && <Popconfirm title={title(group === 'retention' ? 'retentionConfirm' : 'confirm')} onConfirm={() => restore(row.version)}>
          <Button>{title('rollback')}</Button>
        </Popconfirm>}
      </section>)}
    </Drawer>
  </>;
}

export function ManagedPanel({ group }: {group: string}) {
  const { message } = App.useApp();
  const [data, setData] = useState<Snapshot<Values>>();
  const [changes, setChanges] = useState<Record<string, number | null>>({});
  const [query, setQuery] = useState('');
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const refresh = () => setTick(v => v + 1);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    api<Snapshot<Values>>(path(group), { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) { setData(result); setChanges({}); }
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [group, tick]);
  if (failed) return <Button onClick={refresh}>{title('retry')}</Button>;
  if (!data) return <Spin />;
  async function save(reset: boolean) {
    setBusy(true);
    try {
      const result = await api<Snapshot<Values>>(path(group) + (reset ? '/reset' : ''), {
        method: reset ? 'POST' : 'PUT',
        body: JSON.stringify({ version: data?.version, values: reset ? undefined : changes }),
      });
      setData(result);
      setChanges({});
      void message.success(title('saved'));
    } catch (error) {
      void message.error(String(error).includes('422') ? title('invalid') : title('error'));
    } finally { setBusy(false); }
  }
  return <div className="ss-form">
    <section className="ss-card">
      <header className="ss-card-heading"><div><h2>{title(group)}</h2>
        <p>{title(group === 'monitor' ? 'scan' : group === 'retention' ? 'retentionHelp' : group === 'conversation' ? 'runtimeHelp' : 'next')}</p></div></header>
      <Input allowClear placeholder={title('search')} value={query} onChange={e => setQuery(e.target.value)} />
      <div className="ss-params">
        {!Object.keys(data.fields).some(key => (title(key) + key).toLowerCase().includes(query.trim().toLowerCase())) &&
          <p>{title('nomatch')}</p>}
        {Object.entries(data.fields).filter(([key]) => (title(key) + key).toLowerCase().includes(query.trim().toLowerCase())).map(([key, field]) =>
          <div className="ss-param" key={key}>
            <div><strong title={key}>{title(key)}</strong>
              <small>{title('default')} {data.defaults[key]} · {field.minimum} – {field.maximum}</small>
            </div>
            {key in data.overrides && <Tag color="blue">{title('custom')}</Tag>}
            <InputNumber placeholder={String(data.defaults[key])} aria-label={title(key)} min={field.minimum} max={field.maximum}
              step={field.type === 'integer' ? 1 : 0.01} precision={field.type === 'integer' ? 0 : undefined}
              value={key in changes ? changes[key] : data.values[key]}
              onChange={v => setChanges(prev => ({ ...prev, [key]: v }))}/>
          </div>)}
      </div>
    </section>
    <footer className="ss-actions ss-param-actions">
      <Revisions group={group} version={data.version} refresh={refresh} />
      <Button onClick={refresh}>{title('reload')}</Button>
      <Popconfirm title={title(group === 'retention' ? 'retentionConfirm' : 'confirm')} onConfirm={() => save(true)}>
        <Button disabled={busy}>{title('reset')}</Button>
      </Popconfirm>
      <Popconfirm disabled={group !== 'retention'} title={title('retentionConfirm')} onConfirm={() => save(false)}>
        <Button type="primary" disabled={!Object.keys(changes).length}
          loading={busy} onClick={group === 'retention' ? undefined : () => save(false)}>{t('systemSettings.save')}</Button>
      </Popconfirm>
    </footer>
  </div>;
}
