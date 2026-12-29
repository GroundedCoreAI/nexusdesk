import { request } from '../../shared/api/client';
import type copy from './zh-CN.json';

export type State = keyof typeof copy.states;
export type Action = keyof typeof copy.action;
export type Metrics = Record<keyof typeof copy.metrics, number>;
export interface Plan {
  id: string;
  name: string;
  instruction: string;
  revision: number;
  state: State;
  team_id: string | null;
  next_due_at: string | null;
  stop_reason: string | null;
  agent_id: string | null;
  session_policy: keyof typeof copy.sessions;
  conversation_id: string | null;
  busy_policy: keyof typeof copy.policies | null;
  mode: keyof typeof copy.modes;
  timeout_minutes: number | null;
  assignments: { agent_id: string; instruction: string }[];
  guardrails: Partial<
    Record<keyof typeof copy.resources, string[]> & Record<keyof typeof copy.limits, number | string>
  > & { ends_at?: string; approval_mode?: 'each_run' | 'inherit' };
  schedule: {
    kind: 'manual' | 'accepted' | 'once' | 'daily' | 'weekly' | 'monthly' | 'interval' | 'cron';
    timezone?: string;
    at?: string;
    on?: string;
    day?: number;
    weekdays?: number[];
    interval_minutes?: number;
    cron?: string;
  };
}

export const pageSize = 20;
export function listPlans(page: number, q: string, state: string, signal: AbortSignal) {
  const params = new URLSearchParams({ offset: String(page * pageSize), size: String(pageSize + 1) });
  if (q) params.set('q', q);
  if (state) params.set('state', state);
  return request<Plan[]>('/task-plans?' + params, { signal });
}

export function getMetrics(signal: AbortSignal) {
  return request<Metrics>('/task-plans/metrics', { signal });
}

export function applyAction(plan: Plan, action: Action) {
  const base = '/task-plans/' + encodeURIComponent(plan.id);
  const revision = plan.revision;
  if (action === 'run') {
    return request<{ approval_state: string | null }>(base + '/runs', {
      method: 'POST',
      body: JSON.stringify({ revision, request_id: crypto.randomUUID() }),
    });
  }
  return request<Plan>(base + '/state', {
    method: 'POST',
    body: JSON.stringify({ revision, action }),
  });
}
