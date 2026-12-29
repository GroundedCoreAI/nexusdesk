import { useEffect, useState, type FormEvent } from 'react';
import { ApiError, request, type AgentPage } from '../../shared/api/client';
import { eligible, type TeamSummary, type TeamDetail } from '../dispatch/api';
import { Dialog } from './Dialog';
import type { Plan } from './api';
import t from './zh-CN.json';

export interface EditorProps {
  plan?: Plan;
  permissions: string[];
  close: () => void;
  saved: () => void;
}
type Schedule = Plan['schedule'];
type Chat = { id: string; title?: string; agent_id: string; mode: string; preview?: string };
const kinds: Schedule['kind'][] = [
  'manual',
  'once',
  'daily',
  'weekly',
  'monthly',
  'interval',
  'cron',
  'accepted',
];
const limits = {
  max_runs: 1000000,
  max_consecutive_failures: 100,
  run_timeout_seconds: 86400,
  token_budget: 1e12,
  cost_budget_cny: 9999999999.999999,
};
const keys = <T extends object>(obj: T) => Object.keys(obj) as (keyof T)[];
const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([id, text]) => (
    <option key={id} value={id}>
      {text}
    </option>
  ));
const local = (iso?: string) => {
  if (!iso) return '';
  const d = new Date(iso);
  return new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 23);
};

export interface GuardFieldsProps {
  policy: Plan['guardrails'];
  approve: boolean;
}
function GuardFields({ policy, approve }: GuardFieldsProps) {
  return (
    <details className="plan-guards">
      <summary>{t.guard}</summary>
      {approve && (
        <label>
          <input type="checkbox" name="review" defaultChecked={policy.approval_mode === 'each_run'} />
          {t.review}
        </label>
      )}
      <div className="plan-grid">
        <label>
          {t.end}
          <input name="ends_at" type="datetime-local" step="any" defaultValue={local(policy.ends_at)} />
        </label>
        {keys(limits).map((k) => (
          <label key={k}>
            {t.limits[k]}
            <input
              type="number"
              name={k}
              min={k === 'cost_budget_cny' ? 0.00000001 : 1}
              step={k === 'cost_budget_cny' ? 0.00000001 : 1}
              max={limits[k]}
              defaultValue={policy[k]}
            />
          </label>
        ))}
      </div>
      <h3>{t.resourcesTitle}</h3>
      <p>{t.limitHint}</p>
      {keys(t.resources).map((k) => (
        <div className="plan-resource" key={k}>
          <label>
            <input type="checkbox" name={'restrict_' + k} defaultChecked={policy[k] != null} />
            {t.resources[k]}
          </label>
          <input
            name={k}
            aria-label={t.resources[k]}
            defaultValue={policy[k]?.join(', ')}
            onChange={(e) => {
              const box = e.currentTarget.form?.elements.namedItem('restrict_' + k);
              if (box instanceof HTMLInputElement) box.checked = true;
            }}
          />
        </div>
      ))}
    </details>
  );
}

function policyFrom(form: FormData, old: Plan['guardrails']) {
  const policy: Plan['guardrails'] = { ...old, approval_mode: form.has('review') ? 'each_run' : 'inherit' };
  const end = String(form.get('ends_at') || '');
  if (end && (!old.ends_at || +new Date(end) !== +new Date(old.ends_at)))
    policy.ends_at = new Date(end).toISOString();
  if (!end) delete policy.ends_at;
  for (const k of keys(limits)) {
    const value = form.get(k);
    if (value) policy[k] = k === 'cost_budget_cny' ? String(value) : Number(value);
    else delete policy[k];
  }
  for (const k of keys(t.resources)) {
    if (form.has('restrict_' + k))
      policy[k] = String(form.get(k))
        .split(',')
        .map((v) => v.trim())
        .filter(Boolean);
    else delete policy[k];
  }
  return policy;
}

export function PlanEditor({ plan, permissions, close, saved }: EditorProps) {
  const canEmployee = permissions.includes('runtime.run') && permissions.includes('conversation.write');
  const canRead = permissions.includes('conversation.read');
  const [team, setTeam] = useState(plan ? !!plan.team_id : !canEmployee);
  const [target, setTarget] = useState(plan?.team_id || plan?.agent_id || '');
  const [mode, setMode] = useState(plan?.mode || 'single');
  const [steps, setSteps] = useState(
    (plan?.assignments || []).map(({ agent_id, instruction }) => ({ agent_id, instruction })),
  );
  const [session, setSession] = useState(plan?.session_policy || 'new_session');
  const [schedule, setSchedule] = useState<Schedule>(
    plan?.schedule || {
      kind: 'daily',
      at: '09:00',
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    },
  );
  const [choices, setChoices] = useState<{ id: string; name: string }[]>([]);
  const [members, setMembers] = useState<TeamDetail['members']>([]);
  const [chats, setChats] = useState<Chat[]>([]);
  const [error, setError] = useState('');
  const [loadingError, setLoadingError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<string[]>();
  const { kind } = schedule;
  const validZone = () => {
    try {
      new Intl.DateTimeFormat('zh-CN', { timeZone: schedule.timezone ?? 'UTC' });
      return true;
    } catch {
      return false;
    }
  };
  const timed = kind !== 'manual' && kind !== 'accepted';
  const change = (patch: Partial<Schedule>) => {
    setSchedule({ ...schedule, ...patch });
    setPreview(undefined);
  };
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      setLoadingError(false);
      if (team) {
        const teams = await request<TeamSummary[]>('/ai-teams', { signal });
        if (!signal.aborted) setChoices(teams.filter(eligible));
        if (target && mode !== 'single') {
          const detail = await request<TeamDetail>('/ai-teams/' + target, { signal });
          if (!signal.aborted)
            setMembers(
              detail.members.filter(
                (m) =>
                  eligible(m) &&
                  !m.archived &&
                  m.work_enabled !== false &&
                  m.agent_id !== detail.default_agent_id,
              ),
            );
        }
      } else {
        const list: AgentPage['items'] = [];
        for (let page = 1; !signal.aborted; page++) {
          const response = await request<AgentPage>(
            '/agents/catalog?status=published&page_size=50&page=' + page,
            { signal },
          );
          list.push(...response.items);
          if (!response.items.length || list.length >= response.total || !response.total) break;
        }
        if (!signal.aborted)
          setChoices(list.filter((a) => !a.archived && a.work_enabled !== false && a.published_version));
        if (target && session === 'existing_session' && canRead) {
          const all: Chat[] = [];
          for (let page = 1; !signal.aborted; page++) {
            const response = await request<{ items: Chat[]; total: number }>(
              '/conversations?workspace_history=true&status=bot&agent_id=' +
                encodeURIComponent(target) +
                '&page_size=50&page=' +
                page,
              { signal },
            );
            all.push(...response.items);
            if (!response.items.length || all.length >= response.total || !response.total) break;
          }
          if (!signal.aborted) setChats(all.filter((c) => c.agent_id === target && c.mode === 'bot'));
        }
      }
    }
    load().catch(() => {
      if (!signal.aborted) setLoadingError(true);
    });
    return () => controller.abort();
  }, [team, target, mode, session, canRead]);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = new FormData(e.currentTarget);
    const get = (key: string) => String(form.get(key) || '').trim();
    const guardrails = policyFrom(form, plan?.guardrails || {});
    const busy_policy = get('busy') || null;
    if (
      busy_policy === 'parallel' &&
      (session !== 'new_session' || guardrails.token_budget || guardrails.cost_budget_cny)
    )
      return setError(t.invalidBusy);
    if (timed && (!validZone() || (kind === 'weekly' && !schedule.weekdays?.length)))
      return setError(t.invalid);
    if (
      !get('name') ||
      !get('instruction') ||
      !target ||
      (mode !== 'single' && (!steps.length || steps.some((s) => !s.instruction.trim())))
    )
      return setError(t.invalid);
    if (plan && !window.confirm(t.savingHint)) return;
    const body = {
      name: get('name'),
      instruction: get('instruction'),
      schedule,
      guardrails,
      busy_policy,
      ...(team
        ? {
            team_id: target,
            mode,
            timeout_minutes: Number(get('timeout')),
            assignments: mode === 'single' ? [] : steps,
          }
        : {
            agent_id: target,
            session_policy: session,
            conversation_id: session === 'existing_session' ? get('conversation') : null,
          }),
    };
    setBusy(true);
    setError('');
    try {
      await request('/task-plans' + (plan ? '/' + plan.id : ''), {
        method: plan ? 'PUT' : 'POST',
        body: JSON.stringify(plan ? { revision: plan.revision, plan: body } : body),
      });
      saved();
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 409
          ? t.conflict
          : err instanceof ApiError && err.status === 403
            ? t.rejected
            : t.invalid,
      );
    } finally {
      setBusy(false);
    }
  }
  async function showPreview() {
    if (!validZone()) return setError(t.invalid);
    setBusy(true);
    setError('');
    setPreview(undefined);
    try {
      setPreview(
        (
          await request<{ upcoming: string[] }>('/task-plans/preview', {
            method: 'POST',
            body: JSON.stringify(schedule),
          })
        ).upcoming,
      );
    } catch {
      setError(t.invalid);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog title={plan ? t.edit : t.create} close={close} busy={busy}>
      <form onSubmit={submit}>
        <fieldset disabled={busy}>
          {plan && <p>{t.replace}</p>}
          <label>
            {t.name}
            <input required maxLength={120} name="name" defaultValue={plan?.name} />
          </label>
          <label>
            {t.details}
            <textarea
              required
              rows={3}
              maxLength={4000}
              name="instruction"
              defaultValue={plan?.instruction}
            />
          </label>
          <div className="plan-grid">
            <label>
              {t.target}
              <select
                disabled={!!plan}
                value={team ? 'team' : 'employee'}
                onChange={(e) => {
                  setTeam(e.target.value === 'team');
                  setTarget('');
                  setChoices([]);
                  setMembers([]);
                  setChats([]);
                  setSteps([]);
                  setMode('single');
                  setSession('new_session');
                  if (kind === 'accepted') setSchedule({ kind: 'manual' });
                }}
              >
                <option disabled={!canEmployee} value="employee">
                  {t.employee}
                </option>
                <option value="team">{t.team}</option>
              </select>
            </label>
            <label>
              {team ? t.team : t.employee}
              <select
                required
                disabled={!!plan}
                value={target}
                onChange={(e) => {
                  setTarget(e.target.value);
                  setSteps([]);
                  setMembers([]);
                  setChats([]);
                }}
              >
                <option value="">{t.choose}</option>
                {plan && !choices.some((c) => c.id === target) && <option value={target}>{target}</option>}
                {choices.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            {team ? (
              <>
                <label>
                  {t.mode}
                  <select value={mode} onChange={(e) => setMode(e.target.value as Plan['mode'])}>
                    {options(t.modes)}
                  </select>
                </label>
                <label>
                  {t.teamTime}
                  <input
                    type="number"
                    name="timeout"
                    min={1}
                    max={1440}
                    required
                    defaultValue={plan?.timeout_minutes || 60}
                  />
                </label>
              </>
            ) : (
              <label>
                {t.session}
                <select
                  value={session}
                  onChange={(e) => setSession(e.target.value as Plan['session_policy'])}
                >
                  {keys(t.sessions).map((k) => (
                    <option key={k} disabled={!canRead && k !== 'new_session'} value={k}>
                      {t.sessions[k]}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {!team && session === 'existing_session' && (
              <label>
                {t.chat}
                <select key={target} name="conversation" required defaultValue={plan?.conversation_id || ''}>
                  <option value="">{t.choose}</option>
                  {plan?.conversation_id && plan.session_policy === 'existing_session' && (
                    <option value={plan.conversation_id}>
                      {chats.find((c) => c.id === plan.conversation_id)?.title || plan.conversation_id}
                    </option>
                  )}
                  {chats
                    .filter((c) => c.id !== plan?.conversation_id)
                    .map((c) => (
                      <option value={c.id} key={c.id}>
                        {c.title || c.preview || c.id}
                      </option>
                    ))}
                </select>
              </label>
            )}
            <label>
              {t.busy}
              <select name="busy" defaultValue={plan?.busy_policy || ''}>
                <option value="">{t.default}</option>
                {options(t.policies)}
              </select>
            </label>
          </div>
          {loadingError && <p role="alert">{t.missing}</p>}
          {team && mode !== 'single' && (
            <>
              <p>{t.parallelHint}</p>
              {steps.map((s, i) => (
                <div key={s.agent_id} className="plan-resource">
                  <label>
                    {i + 1}. {members.find((m) => m.agent_id === s.agent_id)?.name || s.agent_id}
                    <textarea
                      aria-label={t.assignment}
                      required
                      maxLength={1000}
                      value={s.instruction}
                      onChange={(e) =>
                        setSteps(
                          steps.map((row) => (row === s ? { ...row, instruction: e.target.value } : row)),
                        )
                      }
                    />
                  </label>
                  <button type="button" onClick={() => setSteps(steps.filter((row) => row !== s))}>
                    {t.remove}
                  </button>
                </div>
              ))}
              <select
                value=""
                aria-label={t.add}
                disabled={steps.length >= 10}
                onChange={(e) => setSteps([...steps, { agent_id: e.target.value, instruction: '' }])}
              >
                <option value="" disabled>
                  {t.add}
                </option>
                {members
                  .filter((m) => !steps.some((s) => s.agent_id === m.agent_id))
                  .map((m) => (
                    <option key={m.agent_id} value={m.agent_id}>
                      {m.name}
                    </option>
                  ))}
              </select>
            </>
          )}
          <h3>{t.rule}</h3>
          <div className="plan-grid">
            <label>
              {t.kind}
              <select
                value={kind}
                onChange={(e) => {
                  const next = e.target.value as Schedule['kind'];
                  setPreview(undefined);
                  setSchedule({
                    kind: next,
                    timezone: schedule.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone,
                    ...(['once', 'daily', 'weekly', 'monthly'].includes(next) ? { at: '09:00' } : {}),
                    ...(next === 'weekly'
                      ? { weekdays: [1] }
                      : next === 'monthly'
                        ? { day: 1 }
                        : next === 'interval'
                          ? { interval_minutes: 60 }
                          : next === 'cron'
                            ? { cron: '0 9 * * 1-5' }
                            : {}),
                  });
                }}
              >
                {kinds
                  .filter((k) => team || k !== 'accepted')
                  .map((k) => (
                    <option key={k} value={k}>
                      {t[k]}
                    </option>
                  ))}
              </select>
            </label>
            {timed && (
              <label>
                {t.timezone}
                <input
                  required
                  maxLength={100}
                  list="plan-zones"
                  value={schedule.timezone ?? 'UTC'}
                  onChange={(e) => change({ timezone: e.target.value })}
                />
                <datalist id="plan-zones">
                  {['UTC', ...(Intl.supportedValuesOf?.('timeZone') || [])].map((zone) => (
                    <option key={zone} value={zone} />
                  ))}
                </datalist>
              </label>
            )}
            {kind === 'once' && (
              <label>
                {t.date}
                <input
                  type="date"
                  required
                  value={schedule.on || ''}
                  onChange={(e) => change({ on: e.target.value })}
                />
              </label>
            )}
            {['once', 'daily', 'weekly', 'monthly'].includes(kind) && (
              <label>
                {t.time}
                <input
                  type="time"
                  required
                  value={schedule.at || ''}
                  onChange={(e) => change({ at: e.target.value })}
                />
              </label>
            )}
            {kind === 'monthly' && (
              <label>
                {t.day}
                <input
                  type="number"
                  min={1}
                  max={31}
                  required
                  value={schedule.day || ''}
                  onChange={(e) => change({ day: +e.target.value })}
                />
              </label>
            )}
            {kind === 'interval' && (
              <label>
                {t.minutes}
                <input
                  type="number"
                  min={1}
                  max={525600}
                  required
                  value={schedule.interval_minutes || ''}
                  onChange={(e) => change({ interval_minutes: +e.target.value })}
                />
              </label>
            )}
            {kind === 'cron' && (
              <label>
                {t.cron}
                <input
                  required
                  maxLength={128}
                  value={schedule.cron || ''}
                  onChange={(e) => change({ cron: e.target.value })}
                />
              </label>
            )}
          </div>
          {kind === 'weekly' && (
            <div className="plan-days">
              {t.weekday}
              {t.weekdays.map((d, i) => {
                const days = schedule.weekdays || [];
                return (
                  <label key={d}>
                    <input
                      type="checkbox"
                      checked={days.includes(i + 1)}
                      onChange={(e) =>
                        change({
                          weekdays: e.target.checked
                            ? [...days, i + 1].sort()
                            : days.filter((v) => v !== i + 1),
                        })
                      }
                    />
                    {d}
                  </label>
                );
              })}
            </div>
          )}
          {timed && (
            <button type="button" onClick={showPreview}>
              {t.preview}
            </button>
          )}
          {timed && preview && (
            <div role="status">
              {preview.length ? t.upcoming : t.past}
              {preview.map((iso) => (
                <p key={iso}>
                  {new Date(iso).toLocaleString('zh-CN', { timeZone: schedule.timezone || 'UTC' })} ·{' '}
                  {schedule.timezone || 'UTC'}
                </p>
              ))}
            </div>
          )}
          <GuardFields policy={plan?.guardrails || {}} approve={permissions.includes('approval.process')} />
        </fieldset>
        {error && <p role="alert">{error}</p>}
        <footer>
          <button type="button" disabled={busy} onClick={close}>
            {t.cancel}
          </button>
          <button className="primary" disabled={busy}>
            {t.save}
          </button>
        </footer>
      </form>
    </Dialog>
  );
}
