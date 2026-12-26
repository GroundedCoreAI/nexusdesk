import { useEffect, useRef, useState } from 'react';
import { ApiError, request } from '../../shared/api/client';
import type { TeamEligibility, TeamTask } from '../../../../frontend/src/features/agents/employeeTeamTypes';
import copy from './zh-CN.json';

export type { TeamSummary, TeamDetail, TeamTask, DispatchMode, Assignment, TeamMember } from '../../../../frontend/src/features/agents/employeeTeamTypes';

export function reason(code?: string | null) {
  return code ? (copy.reasons as Record<string,string>)[code] ?? code : copy.blocked;
}

function errorText(error: unknown, fallback: string) {
  if (error instanceof ApiError) {
    if (Object.hasOwn(copy.reasons, error.code)) return reason(error.code);
    if (error.status === 403) return copy.forbidden;
    if (error.status === 404) return copy.missing;
    if (error.status === 422 || error.status === 409) return fallback + ' (' + error.code + ')';
  }
  return fallback;
}

export const eligible = (entry: TeamEligibility) =>
  entry.executor_eligible && entry.engine_label === 'Codex CLI';

export function Availability({ entry }: { entry: TeamEligibility }) {
  return eligible(entry)
    ? <span className="ws-state completed">{entry.engine_label} · {copy.ready}</span>
    : <span className="ws-state failed">{reason(entry.executor_block_reason || 'ai_team_codex_cli_required')}</span>;
}

export function useResource<T>(path: string, poll?: (data: T) => boolean | number) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string }>();
  const [revision, setRevision] = useState(0);
  const refresh = () => setRevision(value => value + 1);
  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    async function load() {
      try {
        const data = await request<T>(path, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setResult({ path, data });
        const delay = poll?.(data);
        if (delay) timer = window.setTimeout(load, typeof delay==='number' ? delay : 3500);
      } catch (error) {
        if (!controller.signal.aborted) setResult({ path, error: errorText(error, copy.error) });
      }
    }
    void load();
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [path, revision, poll]);
  const current = result?.path === path ? result : undefined;
  const notice = current?.error
    ? <p role="alert">{current.error} <button onClick={refresh}>{copy.retryLoad}</button></p>
    : !current && <p role="status">{copy.loading}</p>;
  return {data: current?.data, notice, refresh};
}

export function taskUrl(team: string, id: string) {
  return '#/work/' + team + '/' + id;
}

// Keep the id on uncertain responses so a retry cannot enqueue a second run.
export function useMutation(team: string, onChange: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const key = useRef({signature: '', id: ''});
  const pending = useRef(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  async function submit(body: object, taskId?: string) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    const path = '/ai-teams/' + team + '/tasks' + (taskId ? '/' + taskId + '/control' : '');
    const signature = path + JSON.stringify(body);
    try {
      if (key.current.signature !== signature) key.current = { signature, id: crypto.randomUUID() };
      const saved = await request<TeamTask>(path, {
        method: 'POST', body: JSON.stringify({...body, id: key.current.id}),
      });
      if (!mounted.current) return;
      key.current = {signature: '', id: ''};
      onChange();
      window.location.hash = taskUrl(team, saved.id);
    } catch (error) {
      if (mounted.current) setError(errorText(error, copy.sendError));
    } finally {
      pending.current = false;
      if (mounted.current) setBusy(false);
    }
  }
  return {busy, submit, error: error && <p role="alert">{error}</p>};
}
