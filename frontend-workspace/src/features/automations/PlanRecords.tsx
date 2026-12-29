import { useState, useEffect } from 'react';
import { ApiError, request, storeConversation } from '../../shared/api/client';
import { Dialog } from './Dialog';
import { pageSize, type Plan } from './api';
import t from './zh-CN.json';

interface Entry {
  id: string;
  plan_id: string;
  revision: number;
  scheduled_at: string;
  source: string;
  approval_deadline?: string;
  approval_state?: string;
  name?: string;
  instruction?: string;
  executor_id?: string;
  executor_version?: number;
  invocation_status?: string;
  reason?: string;
  error_code?: string;
  steps_total?: number;
  steps_completed?: number;
  started_at?: string;
  finished_at?: string;
  output?: string;
  conversation_id?: string;
  task_id?: string;
  steps?: { status: string; error_code?: string }[];
}
interface Usage {
  tokens: number;
  cost_cny: string;
  missing_cost: boolean;
  missing_tokens: boolean;
}
export interface RecordsProps {
  plan?: Plan;
  permissions: string[];
  close: () => void;
  changed: () => void;
}
const labels: Record<string, string> = { ...t.statuses, ...t.source, ...t.reasons };
const time = (value: string) => new Date(value).toLocaleString('zh-CN');

export function PlanRecords({ plan, permissions, close, changed }: RecordsProps) {
  const [page, setPage] = useState(0);
  const [version, reload] = useState(0);
  const [entries, setEntries] = useState<Entry[]>();
  const [usage, setUsage] = useState<Usage | null>();
  const [detail, setDetail] = useState<Entry>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [now, tick] = useState(Date.now);
  const path = plan ? '/task-plans/' + plan.id + '/runs' : '/task-plans/approvals';
  useEffect(() => {
    if (plan) return;
    const timer = setInterval(() => tick(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [plan]);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setEntries(undefined);
    setDetail(undefined);
    request<Entry[]>(path + '?offset=' + page * pageSize + '&size=' + (pageSize + 1), { signal })
      .then((rows) => {
        if (signal.aborted) return;
        if (!rows.length && page) setPage(page - 1);
        else setEntries(rows);
      })
      .catch(() => {
        if (!signal.aborted) {
          setEntries([]);
          setMessage(t.failed);
        }
      });
    if (plan && permissions.includes('runtime.read')) {
      request<Usage>('/task-plans/' + plan.id + '/usage', { signal })
        .then((u) => {
          if (!signal.aborted) setUsage(u);
        })
        .catch(() => {
          if (!signal.aborted) setUsage(null);
        });
    }
    return () => controller.abort();
  }, [page, version, path, plan, permissions]);

  async function inspect(row: Entry) {
    if (detail?.id === row.id) {
      setDetail(undefined);
      return;
    }
    setBusy(true);
    setMessage('');
    try {
      setDetail(await request<Entry>(path + '/' + row.id));
    } catch {
      setMessage(t.failed);
    } finally {
      setBusy(false);
    }
  }
  async function review(row: Entry, decision: 'approve' | 'reject') {
    if (busy || !window.confirm(t[decision] + '「' + row.name + '」？' + t.decision)) return;
    setBusy(true);
    try {
      await request('/task-plans/' + row.plan_id + '/runs/' + row.id + '/approval', {
        method: 'POST',
        body: JSON.stringify({ decision, revision: row.revision }),
      });
      setMessage(t.reviewed);
    } catch (err) {
      setMessage(err instanceof ApiError && err.status === 409 ? t.stale : t.unknown);
    } finally {
      setBusy(false);
      reload((v) => v + 1);
      changed();
    }
  }
  return (
    <Dialog title={plan ? t.history + ' · ' + plan.name : t.inbox} close={close} busy={busy}>
      <div className="plan-resource">
        <span>
          {usage === null
            ? t.unknownUsage
            : usage && (
                <>
                  {t.usage} · {usage.tokens} {t.tokens} · {usage.cost_cny} {t.cny}
                  {(usage.missing_cost || usage.missing_tokens) && ' · ' + t.unknownUsage}
                </>
              )}
        </span>
        <button
          disabled={busy}
          onClick={() => {
            setMessage('');
            reload((v) => v + 1);
            changed();
          }}
        >
          {t.refresh}
        </button>
      </div>
      {message && <p role="status">{message}</p>}
      {!entries
        ? t.loading
        : !entries.length && !message
          ? t.noRuns
          : entries.slice(0, pageSize).map((row) => {
              const expired = !!row.approval_deadline && Date.parse(row.approval_deadline) <= now;
              const reason = row.error_code || row.reason;
              return (
                <article key={row.id}>
                  <strong>{plan ? labels[row.invocation_status!] || row.invocation_status : row.name}</strong>
                  <p>
                    {labels[row.source] || row.source} · {t.when} {time(row.scheduled_at)}
                  </p>
                  {reason && (
                    <p>
                      {t.reason} · {labels[reason] || reason}
                    </p>
                  )}
                  {!!row.steps_total && (
                    <p>
                      {t.progress} {row.steps_completed}/{row.steps_total}
                    </p>
                  )}
                  {plan ? (
                    <button
                      disabled={busy}
                      aria-expanded={detail?.id === row.id}
                      onClick={() => inspect(row)}
                    >
                      {t.view}
                    </button>
                  ) : (
                    <>
                      <p>
                        {t.targetVersion} · {row.executor_id} / {row.executor_version}
                      </p>
                      <pre>{row.instruction}</pre>
                      <p>
                        {t.deadline} {time(row.approval_deadline!)}
                      </p>
                      {expired ? (
                        t.expired
                      ) : (
                        <footer>
                          <button disabled={busy} onClick={() => review(row, 'reject')}>
                            {t.reject}
                          </button>
                          <button className="primary" disabled={busy} onClick={() => review(row, 'approve')}>
                            {t.approve}
                          </button>
                        </footer>
                      )}
                    </>
                  )}
                  {detail?.id === row.id && (
                    <>
                      {detail.started_at && (
                        <p>
                          {t.start} {time(detail.started_at)}
                        </p>
                      )}
                      {detail.finished_at && (
                        <p>
                          {t.finish} {time(detail.finished_at)}
                        </p>
                      )}
                      <ol>
                        {detail.steps?.map((s, i) => (
                          <li key={i}>
                            {labels[s.status] || s.status} {s.error_code}
                          </li>
                        ))}
                      </ol>
                      {detail.output && (
                        <>
                          <h3>{t.output}</h3>
                          <pre>{detail.output}</pre>
                        </>
                      )}
                      {plan?.team_id && detail.task_id && (
                        <a className="ws-link" href={'#/work/' + plan.team_id + '/' + detail.task_id}>
                          {t.work}
                        </a>
                      )}
                      {plan?.agent_id &&
                        detail.conversation_id &&
                        permissions.includes('runtime.run') &&
                        permissions.includes('conversation.read') && (
                          <button
                            onClick={() => {
                              storeConversation({
                                id: detail.conversation_id!,
                                agentId: plan.agent_id!,
                                agentName: t.employee,
                              });
                              window.location.hash = '#/employee-chat/' + plan.agent_id;
                            }}
                          >
                            {t.jump}
                          </button>
                        )}
                    </>
                  )}
                </article>
              );
            })}
      {entries && (page > 0 || entries.length > pageSize) && (
        <footer>
          <button disabled={busy || !page} onClick={() => setPage(page - 1)}>
            {t.back}
          </button>
          <button disabled={busy || entries.length <= pageSize} onClick={() => setPage(page + 1)}>
            {t.more}
          </button>
        </footer>
      )}
    </Dialog>
  );
}
