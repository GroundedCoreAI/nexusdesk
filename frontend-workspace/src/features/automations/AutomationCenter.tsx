import { useEffect, useRef, useState } from 'react';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
  SearchOutlined,
  ScheduleOutlined,
  TeamOutlined,
  ThunderboltOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { ApiError } from '../../shared/api/client';
import { applyAction, getMetrics, listPlans, pageSize, type Plan, type Metrics, type Action } from './api';
import t from './zh-CN.json';
import { PlanEditor } from './PlanEditor';
import { PlanRecords } from './PlanRecords';
import './center.css';

export interface AutomationCenterProps {
  permissions: string[];
  canSubmit: boolean;
  canApprove: boolean;
}

const indicators = {
  enabled: CheckCircleOutlined,
  triggered_today: ThunderboltOutlined,
  pending: ClockCircleOutlined,
  awaiting_approval: SafetyCertificateOutlined,
};

function rule(s: Plan['schedule']) {
  switch (s.kind) {
    case 'once':
      return `${t.once} ${s.on} ${s.at}`;
    case 'daily':
      return `${t.daily} ${s.at}`;
    case 'weekly':
      return `${t.weekly}${s.weekdays?.map((day) => t.weekdays[day - 1]).join('、')} ${s.at}`;
    case 'monthly':
      return `${t.monthly} ${s.day} ${t.day} ${s.at}`;
    case 'interval':
      return `${t.interval} ${s.interval_minutes} ${t.minutes}`;
    case 'cron':
      return `${t.cron} ${s.cron}`;
    default:
      return t[s.kind];
  }
}

const date = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' });
const reasons: Record<string, string> = t.reasons;
function actions(plan: Plan, canApprove: boolean): Action[] {
  if (plan.state === 'enabled') return plan.schedule.kind === 'accepted' ? ['pause'] : ['run', 'pause'];
  if (plan.guardrails?.approval_mode === 'each_run' && !canApprove) return [];
  return plan.state === 'paused' || plan.state === 'draft' ? ['enable'] : [];
}

export function AutomationCenter({ canSubmit, canApprove, permissions }: AutomationCenterProps) {
  const [panel, setPanel] = useState<{ kind: 'editor' | 'records'; plan?: Plan }>();
  const close = () => setPanel(undefined);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [state, setState] = useState('');
  const [page, setPage] = useState(0);
  const [version, refresh] = useState(0);
  const [metrics, setMetrics] = useState<Metrics | null>();
  const [rows, setRows] = useState<Plan[]>();
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [selection, select] = useState<{ plan: Plan; action: Action }>();
  const [saving, setSaving] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search.trim() !== query) {
        setPage(0);
        setQuery(search.trim());
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [search, query]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    getMetrics(signal)
      .then((value) => {
        if (!signal.aborted) setMetrics(value);
      })
      .catch(() => {
        if (!signal.aborted) setMetrics(null);
      });
    return () => controller.abort();
  }, [version]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setRows(undefined);
    setError('');
    listPlans(page, query, state, signal)
      .then((items) => {
        if (signal.aborted) return;
        if (!items.length && page) setPage(page - 1);
        else setRows(items);
      })
      .catch((cause) => {
        if (signal.aborted) return;
        const status = cause instanceof ApiError ? cause.status : 0;
        setError(status === 403 ? t.denied : status === 404 ? t.disabled : t.failed);
      });
    return () => controller.abort();
  }, [page, query, state, version]);

  useEffect(() => {
    if (selection) dialog.current?.showModal();
    else dialog.current?.close();
  }, [selection]);

  async function confirm() {
    if (!selection || saving) return;
    setSaving(true);
    try {
      const result = await applyAction(selection.plan, selection.action);
      setNotice(
        'approval_state' in result && result.approval_state === 'pending'
          ? t.awaiting
          : t.success[selection.action],
      );
    } catch (cause) {
      const status = cause instanceof ApiError ? cause.status : 0;
      setNotice(
        status === 409
          ? t.stale
          : status === 403
            ? t.rejected
            : status >= 400 && status < 500
              ? t.blocked
              : t.unknown,
      );
    } finally {
      setSaving(false);
      select(undefined);
      refresh((v) => v + 1);
    }
  }

  const filtered = !!(query || state);
  const unavailable = error === t.denied || error === t.disabled;
  return (
    <section className="page automation">
      <header>
        <h1>{t.title}</h1>
        <div className="plan-buttons">
          {!unavailable && canSubmit && canApprove && (
            <button onClick={() => setPanel({ kind: 'records' })}>
              {t.inbox} ({metrics?.awaiting_approval ?? '—'})
            </button>
          )}
          {!unavailable && canSubmit && (
            <button className="primary" onClick={() => setPanel({ kind: 'editor' })}>
              {t.create}
            </button>
          )}
          <button
            disabled={saving}
            onClick={() => {
              setNotice('');
              refresh((v) => v + 1);
            }}
          >
            <ReloadOutlined />
            {t.refresh}
          </button>
        </div>
      </header>
      <p>{canSubmit ? t.subtitle : t.readonly + t.subtitle}</p>
      {!unavailable && (
        <>
          {metrics === null ? (
            <p>{t.metricsFailed}</p>
          ) : (
            <dl className="auto-stats">
              {(Object.keys(indicators) as (keyof Metrics)[]).map((key) => {
                const Icon = indicators[key];
                return (
                  <div key={key}>
                    <dt>
                      <Icon aria-hidden="true" />
                      {t.metrics[key]}
                    </dt>
                    <dd>{metrics?.[key] ?? '—'}</dd>
                  </div>
                );
              })}
            </dl>
          )}
          <div className="auto-tools">
            <label>
              <SearchOutlined />
              <input
                type="search"
                maxLength={120}
                value={search}
                aria-label={t.search}
                placeholder={t.search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <select
              aria-label={t.filter}
              value={state}
              onChange={(e) => {
                setPage(0);
                setState(e.target.value);
              }}
            >
              <option value="">{t.all}</option>
              {Object.entries(t.states).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            {filtered && (
              <button
                onClick={() => {
                  setSearch('');
                  setQuery('');
                  setState('');
                  setPage(0);
                }}
              >
                {t.reset}
              </button>
            )}
          </div>
        </>
      )}
      {notice && <p role="status">{notice}</p>}
      {error ? (
        <p role="alert">{error}</p>
      ) : !rows ? (
        <p role="status">{t.loading}</p>
      ) : !rows.length ? (
        <div className="auto-empty">
          <ScheduleOutlined />
          <h2>{filtered ? t.noMatch : t.empty}</h2>
          {!filtered && <p>{t.emptyHint}</p>}
        </div>
      ) : (
        <>
          <div className="auto-list">
            <div className="auto-row auto-head" aria-hidden="true">
              <span>{t.name}</span>
              <span>{t.rule}</span>
              <span>{t.next}</span>
              <span>{t.status}</span>
              <span>{t.actions}</span>
            </div>
            {rows.slice(0, pageSize).map((plan) => (
              <article className="auto-row" key={plan.id} aria-label={plan.name}>
                <div>
                  <details>
                    <summary>{plan.name}</summary>
                    <small>{t.details}</small>
                    <p>{plan.instruction}</p>
                  </details>
                  <small>
                    {plan.team_id ? (
                      <>
                        <TeamOutlined /> {t.team}
                      </>
                    ) : (
                      <>
                        <UserOutlined /> {t.employee}
                      </>
                    )}
                    {plan.guardrails?.approval_mode === 'each_run' && ' · ' + t.review}
                  </small>
                </div>
                <div>
                  <span className="auto-label">{t.rule}</span>
                  {rule(plan.schedule)}
                  {!['manual', 'accepted', 'interval'].includes(plan.schedule.kind) && (
                    <small>{plan.schedule.timezone || 'UTC'}</small>
                  )}
                </div>
                <div>
                  <span className="auto-label">{t.next}</span>
                  {plan.next_due_at ? (
                    <time dateTime={plan.next_due_at}>{date.format(new Date(plan.next_due_at))}</time>
                  ) : (
                    '—'
                  )}
                </div>
                <div>
                  <span className={'auto-state ' + plan.state}>{t.states[plan.state]}</span>
                  {plan.stop_reason && <small>{reasons[plan.stop_reason] ?? t.stop}</small>}
                </div>
                <div className="auto-actions">
                  <button onClick={() => setPanel({ kind: 'records', plan })}>{t.history}</button>
                  {canSubmit && plan.state !== 'archived' && (
                    <>
                      {(canApprove || plan.guardrails?.approval_mode !== 'each_run') && (
                        <button onClick={() => setPanel({ kind: 'editor', plan })}>{t.edit}</button>
                      )}
                      {([...actions(plan, canApprove), 'archive'] as Action[]).map((action) => (
                        <button key={action} disabled={saving} onClick={() => select({ plan, action })}>
                          {t.action[action]}
                        </button>
                      ))}
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>
          {(page > 0 || rows.length > pageSize) && (
            <footer>
              <button disabled={!page} onClick={() => setPage(page - 1)}>
                {t.back}
              </button>
              {t.page.replace('{n}', String(page + 1))}
              <button disabled={rows.length <= pageSize} onClick={() => setPage(page + 1)}>
                {t.more}
              </button>
            </footer>
          )}
        </>
      )}
      {panel?.kind === 'editor' && (
        <PlanEditor
          permissions={permissions}
          plan={panel.plan}
          close={close}
          saved={() => {
            close();
            setNotice(t.saved);
            setPage(0);
            setSearch('');
            setQuery('');
            setState('');
            refresh((v) => v + 1);
          }}
        />
      )}
      {panel?.kind === 'records' && (
        <PlanRecords
          plan={panel.plan}
          permissions={permissions}
          close={close}
          changed={() => refresh((v) => v + 1)}
        />
      )}
      <dialog
        ref={dialog}
        aria-labelledby="auto-confirm"
        onCancel={(e) => {
          e.preventDefault();
          if (!saving) select(undefined);
        }}
      >
        {selection && (
          <>
            <h2 id="auto-confirm">
              {t.action[selection.action]}「{selection.plan.name}」
            </h2>
            <p>{t.confirm[selection.action]}</p>
            <footer>
              <button disabled={saving} onClick={() => select(undefined)}>
                {t.cancel}
              </button>
              <button className="primary" disabled={saving} onClick={confirm}>
                {saving ? t.working : t.action[selection.action]}
              </button>
            </footer>
          </>
        )}
      </dialog>
    </section>
  );
}
