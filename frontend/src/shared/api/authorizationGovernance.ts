import { api } from './client';

const root = '/authorization/governance';
type BatchStore = 'grants' | 'knowledge';

export interface GovernanceCapabilities {
  workspace_id: string;
  read: boolean;
  export: boolean;
  preview: boolean;
  commit: boolean;
}

export interface DecisionMetadata {
  correlation_id: string;
  created_at: string;
  resource_type: string | null;
  action: string | null;
  decision: string | null;
  reason_code: string | null;
  policy_version: string | null;
}

export interface DecisionPage {
  items: DecisionMetadata[];
  cursor: string | null;
}

export interface BatchPreview {
  id: string;
  revision: number;
  creates: number;
  revokes: number;
  expires_at: string;
}

interface BatchResult {
  ids: string[];
  changed: boolean[];
  revision: number;
}

export const governanceCapabilities = (signal: AbortSignal, workspace?: string) =>
  api<GovernanceCapabilities>(root + '/capabilities', { signal, headers:workspace ? {'X-Workspace-ID':workspace} : undefined });

export function governanceDecisionPage(
  workspace: string, cursor: string | null, correlation: string, exported = false, signal?: AbortSignal,
) {
  const query = new URLSearchParams({ limit: '25' });
  if (correlation) query.set('correlation_id', correlation);
  if (cursor) query.set('cursor', cursor);
  const suffix = exported ? '/export' : '';
  return api<DecisionPage>(root + '/decisions' + suffix + '?' + query, {
    headers: { 'X-Workspace-ID': workspace }, signal,
  });
}

// Export is independently authorized on every page. Never mix in the read response.
export async function exportDecisions(workspace: string, correlation: string, signal: AbortSignal) {
  const seen = new Set<string>();
  const items: DecisionMetadata[] = [];
  let cursor: string | null = null;
  do {
    const page = await governanceDecisionPage(workspace, cursor, correlation, true, signal);
    items.push(...page.items);
    cursor = page.cursor;
    if (cursor && seen.has(cursor)) throw new Error('invalid_cursor');
    if (cursor) seen.add(cursor);
  } while (cursor);
  return items;
}

export function previewGovernanceBatch(workspace: string, store: BatchStore, body: unknown) {
  return api<BatchPreview>(`${root}/${store}/batches/preview`, {
    method: 'POST',
    headers: { 'X-Workspace-ID': workspace },
    body: JSON.stringify(body),
  });
}

export function commitGovernanceBatch(
  workspace: string, store: BatchStore, preview: string, replay: string, body: unknown,
) {
  return api<BatchResult>(`${root}/${store}/batches/${encodeURIComponent(preview)}/commit`, {
    method: 'POST',
    headers: { 'X-Workspace-ID': workspace, 'Idempotency-Key': replay },
    body: JSON.stringify(body),
  });
}

export interface AuthorizationEvent {
  id: number;
  created_at: string;
  actor: string;
  category: 'members' | 'roles' | 'resources';
  action: string;
  target: string;
  resource: string;
  person?: string;
  delta: Record<string, string | string[]>;
}

export interface ChangePage {
  complete?: boolean;
  has_more?: boolean;
  items: AuthorizationEvent[];
  total: number | null;
  members: number | null;
  roles: number | null;
  resources: number | null;
  operations: string[];
}

export function authorizationChanges(workspace: string, filters: URLSearchParams, signal: AbortSignal) {
  return api<ChangePage>('/authorization/audit/changes?' + filters, {
    headers: { 'X-Workspace-ID': workspace }, signal,
  });
}
