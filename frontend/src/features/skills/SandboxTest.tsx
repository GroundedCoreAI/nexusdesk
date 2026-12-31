import { useEffect, useState } from 'react';
import { Alert, Button, Input, Space, Tag } from 'antd';
import { api, post } from '../../shared/api/client';
import { currentWorkspace } from '../../shared/api/consoleScope';
import { DiagnosticTimeline } from '../../shared/components/ExecutionSteps';
import { t, errorText } from '../../i18n';

interface Job {
  request_id: string;
  status: string;
  cleanup: string;
  cancelled: boolean;
  total_cents: number | null;
}

export function SandboxTest({
  skillKey,
  revision,
  digest,
  disabled,
}: {
  skillKey: string;
  revision: number;
  digest: string;
  disabled: boolean;
}) {
  const workspace = currentWorkspace();
  const path = '/skills/' + encodeURIComponent(skillKey) + '/sandbox-runs';
  const storage = JSON.stringify([workspace, path, revision, digest]);
  const [rid, setRid] = useState(() => sessionStorage.getItem(storage));
  const [job, setJob] = useState<Job>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [input, setInput] = useState('1250,1250');
  const items = input.split(',').map(Number);
  const valid = /^\d+(,\d+){0,31}$/.test(input) && items.every((n) => n <= 1000000);
  const finished = job?.cleanup === 'verified';
  const url = path + '/' + rid;
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!rid || finished) return;
    const controller = new AbortController();
    let timer: number | undefined;
    async function poll() {
      try {
        const data = await api<Job>(url, { signal: controller.signal, cache: 'no-store' });
        if (controller.signal.aborted || currentWorkspace() !== workspace) return;
        setJob(data);
        setError('');
        if (data.cleanup !== 'verified')
          timer = window.setTimeout(poll, data.cleanup === 'pending' ? 2000 : 15000);
      } catch (e) {
        if (!controller.signal.aborted) setError(errorText(e instanceof Error ? e.message : String(e)));
      }
    }
    void poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [rid, url, finished, retry, workspace]);

  async function submit() {
    const request_id = crypto.randomUUID();
    setBusy(true);
    setError('');
    sessionStorage.setItem(storage, request_id);
    try {
      const data = await post<Job>(path, { request_id, revision, digest, input: { items } });
      if (currentWorkspace() === workspace) {
        setJob(data);
        setRid(request_id);
      }
    } catch (e) {
      setError(errorText(e instanceof Error ? e.message : String(e)));
      if (e instanceof Error && /^4\d\d ·/.test(e.message)) {
        sessionStorage.removeItem(storage);
        setRid(null);
      } else setRid(request_id);
      setJob(undefined);
    } finally {
      setBusy(false);
    }
  }
  async function cancel() {
    try {
      await api<Job>(url, { method: 'DELETE' });
      setRetry((r) => r + 1);
    } catch (e) {
      setError(errorText(e instanceof Error ? e.message : String(e)));
    }
  }
  return (
    <section className="skill-test-history">
      <h2>{t('sandbox.title')}</h2>
      <p>{t('sandbox.cents')}</p>
      <Space wrap>
        <Input
          aria-label={t('sandbox.cents')}
          maxLength={255}
          value={input}
          status={valid ? undefined : 'error'}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button loading={busy} disabled={disabled || !valid || (!!rid && !finished)} onClick={submit}>
          {t('sandbox.submit')}
        </Button>
        {rid && !finished && job && (
          <Button disabled={job.cancelled} onClick={cancel}>
            {t('sandbox.cancel')}
          </Button>
        )}
        {job && (
          <Tag>
            {t('runDetail.step.sandbox.' + job.status)} ·{' '}
            {job.cleanup === 'pending' ? t('sandbox.pending') : t('runDetail.step.sandbox.' + job.cleanup)}
          </Tag>
        )}
        {job?.total_cents != null && (
          <strong>
            {t('sandbox.total')} {job.total_cents}
          </strong>
        )}
      </Space>
      {error && (
        <Alert
          type="warning"
          title={error}
          action={
            <Space>
              <Button onClick={() => setRetry((r) => r + 1)}>{t('runDetail.reload')}</Button>
              {!job && (
                <Button
                  onClick={() => {
                    sessionStorage.removeItem(storage);
                    setRid(null);
                    setError('');
                  }}
                >
                  {t('sandbox.dismiss')}
                </Button>
              )}
            </Space>
          }
        />
      )}
      {rid && <code>{rid}</code>}
      {job && <DiagnosticTimeline key={url} path={url + '/steps'} finished={finished} />}
    </section>
  );
}
